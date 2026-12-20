"""Run the paper’s 17 Repair ProVerif queries serially on native Windows."""

from argparse import ArgumentParser
from collections import Counter
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryFile
import time

ROOT = Path(__file__).resolve().parent
TOOL_VERSION = "2.05"
TOOL_SHA256 = "702273912616a46919d5a2ecd0c5465cffdea9ff66296171d44d01d1700b8894"
WALL_LIMIT = 180
MIB = 1024**2
MIN_AVAILABLE = 6000 * MIB
MAX_PEAK = 5500 * MIB

SIGNATURES = {
    "Q01": ("SecretMS(", "attacker_bitstring("),
    "Q02": ("SecretCSig(", "attacker_bitstring("),
    "Q03": ("SecretCEnc(", "attacker_bitstring("),
    "Q04": ("SecretSSig(", "attacker_bitstring("),
    "Q05": ("SecretSEnc(", "attacker_bitstring("),
    "Q06": ("event(ServerRequest(", "==> event(ClientStart("),
    "Q07": ("event(ClientResponse(", "==> event(ServerResponse("),
    "Q08": ("inj-event(ServerRequest(", "==> inj-event(ClientStart("),
    "Q09": ("event(ClientKey(", "==> event(ServerKey("),
    "Q10": ("event(DirectionCollision)",),
    "Q11": ("event(GenerationCollision)",),
    "Q12": ("attacker_bitstring(clientPayload",),
    "Q13": ("attacker_bitstring(serverPayload",),
    "Q14": ("event(DataAcceptS(", "==> event(DataSentC("),
    "Q15": ("event(DataAcceptC(", "==> event(DataSentS("),
    "Q16": ("event(ClientRenewed)",),
    "Q17": ("event(ServerRenewed)",),
}
RENEWAL = {"Q16": ("ClientRenewed", "ClientStart"), "Q17": ("ServerRenewed", "ServerRequest")}
STATUSES = ("PASS", "FAIL", "INCONCLUSIVE", "NOT_RUN")
RENEWAL_KEYS = {"Q16": "ClientKey", "Q17": "ServerKey"}
QUERY = re.compile(r"^query[ \t]+[\s\S]*?\.", re.MULTILINE)
TRACE_FOUND = "A trace has been found."
TRACE_HEADER = "A more detailed output of the traces is available with"


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.DWORD),
        ("load", wintypes.DWORD),
        ("total_physical", ctypes.c_uint64),
        ("available_physical", ctypes.c_uint64),
        ("total_page_file", ctypes.c_uint64),
        ("available_page_file", ctypes.c_uint64),
        ("total_virtual", ctypes.c_uint64),
        ("available_virtual", ctypes.c_uint64),
        ("available_extended_virtual", ctypes.c_uint64),
    ]


class ProcessCounters(ctypes.Structure):
    _fields_ = [("length", wintypes.DWORD), ("page_fault_count", wintypes.DWORD)] + [
        (name, ctypes.c_size_t)
        for name in (
            "peak_working_set",
            "working_set",
            "quota_peak_paged_pool",
            "quota_paged_pool",
            "quota_peak_nonpaged_pool",
            "quota_nonpaged_pool",
            "page_file_usage",
            "peak_page_file_usage",
        )
    ]


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    pending = path.with_suffix(".json.tmp")
    pending.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pending.replace(path)


def physical_memory():
    reading = MemoryStatus()
    reading.length = ctypes.sizeof(reading)
    function = ctypes.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx
    function.argtypes = [ctypes.POINTER(MemoryStatus)]
    function.restype = wintypes.BOOL
    if not function(ctypes.byref(reading)):
        raise ctypes.WinError(ctypes.get_last_error())
    return reading


def peak_working_set(process):
    counters = ProcessCounters()
    counters.length = ctypes.sizeof(counters)
    function = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    function.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessCounters), wintypes.DWORD]
    function.restype = wintypes.BOOL
    if function(int(process._handle), ctypes.byref(counters), counters.length):
        return counters.peak_working_set
    return None


@contextmanager
def single_runner():
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    api.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    api.CreateMutexW.restype = wintypes.HANDLE
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    api.CloseHandle.restype = wintypes.BOOL
    handle = api.CreateMutexW(None, False, "Local\\HQC_OPCUA_Repair_Core14_Serial_Runner")
    error = ctypes.get_last_error()
    if not handle:
        raise ctypes.WinError(error)
    try:
        if error == 183:  # ERROR_ALREADY_EXISTS
            raise SystemExit("A Repair query runner is already active.")
        yield
    finally:
        api.CloseHandle(handle)


def model_path(name):
    relative = Path(name)
    path = (ROOT / relative).resolve()
    if relative.is_absolute() or not path.is_relative_to(ROOT) or path.suffix != ".pv":
        raise ValueError(f"Unexpected model path: {name}")
    return path


def validate_manifest(manifest, requested):
    models = manifest["models"]
    if [item["id"] for item in models] != list(SIGNATURES):
        raise ValueError("The manifest must contain Q01 through Q17 in order.")

    full_entry = manifest["full_model"]
    full_model = model_path(full_entry["model"]).read_bytes()
    if sha256(full_model).hexdigest() != full_entry["model_sha256"]:
        raise ValueError("Complete model SHA-256 differs from the manifest.")
    full_text = full_model.decode("utf-8")
    full_queries = QUERY.findall(full_text)
    full_process = QUERY.sub("", full_text)
    if len(full_queries) != len(models):
        raise ValueError("Complete model does not contain exactly 17 queries.")
    if sha256(full_process.encode()).hexdigest() != full_entry["query_stripped_model_sha256"]:
        raise ValueError("Complete process SHA-256 differs from the manifest.")

    verified = []
    for item, full_query in zip(models, full_queries, strict=True):
        query_id = item["id"]
        model = model_path(item["model"])
        model_data = model.read_bytes()
        if sha256(model_data).hexdigest() != item["model_sha256"]:
            raise ValueError(f"{query_id}: model SHA-256 differs from manifest")
        text = model_data.decode("utf-8")
        if QUERY.findall(text) != [full_query] or item["query"] != full_query:
            raise ValueError(f"{query_id}: expected the exact query from the complete model")
        expected = "false" if query_id in RENEWAL else "true"
        if item["expected_raw_truth"] != expected:
            raise ValueError(f"{query_id}: unexpected result polarity")
        if QUERY.sub("", text) != full_process:
            raise ValueError(f"{query_id}: differs from the complete process")
        if query_id in requested:
            verified.append((item, model))
    return verified


def renewal_witness(query_id, stdout):
    """Return line numbers only for an actual reconstructed target execution."""
    goal, origin = RENEWAL[query_id]
    key = RENEWAL_KEYS[query_id]
    lines = [line.strip() for line in stdout.splitlines()]
    last_trace_header = 0
    goal_pattern = re.compile(rf"^event {goal}(?:\(\))? at \{{\d+\}} in copy (.+?) \(goal\)$")
    origin_pattern = re.compile(rf"^event {origin}\(.*,\((issue|renew),.*\)\) at \{{\d+\}} in copy (.+)$")
    key_pattern = re.compile(rf"^event {key}\(.*\) at \{{\d+\}} in copy (.+)$")
    for position, line in enumerate(lines):
        if line == TRACE_HEADER:
            last_trace_header = position + 1
        if line != TRACE_FOUND or not last_trace_header:
            continue
        earlier = lines[last_trace_header:position]
        by_copy = {}
        key_by_copy = {}
        for index, trace_line in enumerate(earlier, last_trace_header + 1):
            event = origin_pattern.fullmatch(trace_line)
            if event:
                mode, role_copy = event.groups()
                by_copy.setdefault(role_copy, {}).setdefault(mode, index)
            installed = key_pattern.fullmatch(trace_line)
            if installed:
                key_by_copy.setdefault(installed[1], []).append(index)
            reached = goal_pattern.fullmatch(trace_line)
            if reached:
                phases = by_copy.get(reached[1], {})
                if "issue" not in phases or "renew" not in phases:
                    continue
                issue, renew = phases["issue"], phases["renew"]
                keys = key_by_copy.get(reached[1], [])
                first_key = next((line for line in keys if issue < line < renew), None)
                second_key = next((line for line in keys if renew < line < index), None)
                if first_key and second_key:
                    return {"issue_line": issue, "renew_line": renew, "key_event": key,
                            "issue_key_line": first_key, "renew_key_line": second_key,
                            "goal_line": index, "trace_found_line": position + 1}
    return None


def interpret(query_id, exit_code, stop, stdout, stderr):
    results = [line[7:] for line in stdout.splitlines()
               if line.startswith("RESULT ") and not line.startswith("RESULT (but ")]
    target_results = [result for result in results if all(
        token in result for token in SIGNATURES[query_id]
    )]
    raw_truth = None
    if len(target_results) == 1:
        match = re.search(r" is (true|false)\.$", target_results[0])
        if match:
            raw_truth = match[1]
    trace = TRACE_FOUND in stdout.splitlines()
    witness = renewal_witness(query_id, stdout) if query_id in RENEWAL and trace else None

    diagnostic = None
    if stop == "wall_clock_limit":
        diagnostic = "TIMEOUT"
        status, reason = "INCONCLUSIVE", f"{WALL_LIMIT} s wall-clock limit reached"
    elif stop == "working_set_limit":
        status, reason = "INCONCLUSIVE", f"{MAX_PEAK // MIB} MiB peak working set limit exceeded"
    elif stop == "host_available_memory_limit":
        status, reason = "INCONCLUSIVE", "available host memory fell below 512 MiB"
    elif stop == "working_set_unavailable":
        status, reason = "INCONCLUSIVE", "could not measure process working set"
    elif exit_code != 0:
        messages = stdout + "\n" + stderr
        if re.search(r"(?im)^(?:Error:|File .+ line \d+|.*(?:Syntax|Type) error)", messages):
            diagnostic = "MODEL_ERROR"
            status, reason = "FAIL", "ProVerif reported a model parse or type error"
        else:
            status, reason = "INCONCLUSIVE", f"ProVerif terminated with exit code {exit_code}"
    elif len(results) != 1 or len(target_results) != 1:
        status, reason = "INCONCLUSIVE", "expected one unambiguous RESULT for the requested query"
    elif query_id in RENEWAL:
        if raw_truth == "false" and witness:
            status, reason = "PASS", "target reached in a reconstructed ISSUE to RENEW execution"
        else:
            status, reason = "INCONCLUSIVE", "expected raw false and reconstructed renewal witness absent"
    elif raw_truth == "true":
        status, reason = "PASS", "target returned true"
    elif raw_truth == "false" and trace:
        diagnostic = "COUNTEREXAMPLE"
        status, reason = "FAIL", "target returned false with reconstructed symbolic trace"
    else:
        status, reason = "INCONCLUSIVE", "no decisive result with the required evidence"
    if status == "INCONCLUSIVE" and diagnostic is None:
        diagnostic = "UNKNOWN" if stop is None else stop.upper()
    return dict(status=status, diagnostic=diagnostic, reason=reason, raw_truth=raw_truth,
                trace_reconstructed=trace, renewal_trace_confirmed=bool(witness),
                renewal_witness=witness)


def execute(item, model, tool, tool_hash, batch):
    query_id = item["id"]
    record = dict(item, proverif_version=TOOL_VERSION, tool_sha256=tool_hash, exit_code=None,
                  wall_seconds=None, peak_working_set_bytes=None, raw_truth=None,
                  trace_reconstructed=False, renewal_trace_confirmed=False, started_utc=None)
    solver_started = False
    with TemporaryFile("w+b", dir=batch) as out, TemporaryFile("w+b", dir=batch) as err:
        guard = {"id": query_id, "checked_utc": utc_now(), "min_available_bytes": MIN_AVAILABLE}
        blockers = []
        try:
            memory = physical_memory()
            guard.update(available_bytes=memory.available_physical, total_bytes=memory.total_physical)
            if memory.available_physical < MIN_AVAILABLE:
                blockers.append(
                    f"Windows available physical memory {memory.available_physical / MIB:.2f} MiB < {MIN_AVAILABLE // MIB} MiB"
                )
        except OSError:
            blockers.append("Windows memory check failed")
        if digest(model) != item["model_sha256"]:
            blockers.append("model SHA-256 changed after validation")
        if blockers:
            record.update(status="NOT_RUN", reason="; ".join(blockers))
        else:
            start_stamp = utc_now()
            start = time.monotonic()
            try:
                process = subprocess.Popen([str(tool), str(model)], cwd=ROOT, stdout=out, stderr=err,
                                           creationflags=subprocess.CREATE_NO_WINDOW)
            except OSError as error:
                code = getattr(error, "winerror", error.errno)
                record.update(status="NOT_RUN", reason=f"Windows could not start ProVerif (OS error {code})")
            else:
                solver_started = True
                record.update(started_utc=start_stamp)
                peak = None
                stop = None
                try:
                    while process.poll() is None:
                        reading = peak_working_set(process)
                        elapsed = time.monotonic() - start
                        if reading is None and process.poll() is None:
                            stop = "working_set_unavailable"
                            break
                        if reading is not None:
                            peak = max(peak or 0, reading)
                            if peak > MAX_PEAK:
                                stop = "working_set_limit"
                                break
                        if physical_memory().available_physical < 512 * MIB:
                            stop = "host_available_memory_limit"
                            break
                        if elapsed >= WALL_LIMIT:
                            stop = "wall_clock_limit"
                            break
                        try:
                            process.wait(timeout=min(0.1, WALL_LIMIT - elapsed))
                        except subprocess.TimeoutExpired:
                            pass
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.wait()
                wall_seconds = time.monotonic() - start
                last = peak_working_set(process)
                if last is not None:
                    peak = max(peak or 0, last)
                if not stop:
                    if peak is None:
                        stop = "working_set_unavailable"
                    elif peak > MAX_PEAK:
                        stop = "working_set_limit"
                    elif wall_seconds >= WALL_LIMIT:
                        stop = "wall_clock_limit"
                record.update(exit_code=process.returncode, wall_seconds=wall_seconds,
                              peak_working_set_bytes=peak, resource_stop=stop)

        out.seek(0)
        err.seek(0)
        stdout, stderr = out.read(), err.read()
    (batch / f"{query_id}.stdout.log").write_bytes(stdout)
    (batch / f"{query_id}.stderr.log").write_bytes(stderr)
    record.update(finished_utc=utc_now(), guard_check=guard, stdout_sha256=sha256(stdout).hexdigest(),
                  stderr_sha256=sha256(stderr).hexdigest())
    if solver_started:
        record.update(interpret(query_id, record["exit_code"], record["resource_stop"],
                                stdout.decode("utf-8", errors="replace"),
                                stderr.decode("utf-8", errors="replace")))
    guard["solver_started"] = solver_started
    record["stdout"] = (batch / f"{query_id}.stdout.log").relative_to(ROOT).as_posix()
    record["stderr"] = (batch / f"{query_id}.stderr.log").relative_to(ROOT).as_posix()
    write_json(batch / f"{query_id}.result.json", record)
    return record


def main():
    global MIN_AVAILABLE, MAX_PEAK, WALL_LIMIT
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--proverif", type=Path, help="Path to the pinned Windows ProVerif 2.05 executable")
    parser.add_argument("--check-models", action="store_true", help="Check inputs without running ProVerif")
    parser.add_argument("--only", nargs="+", choices=tuple(SIGNATURES))
    parser.add_argument("--min-available-mib", type=int, default=MIN_AVAILABLE // MIB)
    parser.add_argument("--max-working-set-mib", type=int, default=MAX_PEAK // MIB)
    parser.add_argument("--wall-seconds", type=int, default=WALL_LIMIT)
    args = parser.parse_args()
    if (args.max_working_set_mib < 1 or args.wall_seconds < 1 or
            args.min_available_mib < args.max_working_set_mib + 500):
        parser.error("Leave at least 500 MiB of host memory above the solver cap.")
    MIN_AVAILABLE = args.min_available_mib * MIB
    MAX_PEAK = args.max_working_set_mib * MIB
    WALL_LIMIT = args.wall_seconds
    manifest_path = ROOT / "model_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    jobs = validate_manifest(manifest, args.only or SIGNATURES)
    if args.check_models:
        print("Verified the complete model and all 17 single-query inputs.")
        return
    if os.name != "nt":
        parser.error("Use native Windows Python to measure physical memory and working set.")
    if args.proverif is None:
        parser.error("--proverif is required for a verification run.")
    tool = args.proverif.resolve()
    try:
        tool_hash = digest(tool)
    except OSError:
        parser.error("Cannot read the ProVerif executable.")
    if tool_hash != TOOL_SHA256:
        parser.error("ProVerif executable SHA-256 differs from the pinned Windows 2.05 release.")

    with single_runner():
        batch = ROOT / "runs" / datetime.now(timezone.utc).strftime("batch_%Y%m%dT%H%M%S%fZ")
        batch.mkdir(parents=True)
        print(f"BATCH {batch}", flush=True)
        write_json(batch / "run_manifest.json", {
            "started_utc": utc_now(), "runner_sha256": digest(Path(__file__)),
            "model_manifest_sha256": digest(manifest_path),
            "tool_sha256": tool_hash, "expected_tool_sha256": TOOL_SHA256,
            "proverif_version": TOOL_VERSION, "max_workers": 1, "jobs": [item for item, _ in jobs],
            "wall_limit_seconds": WALL_LIMIT, "peak_working_set_limit_bytes": MAX_PEAK,
            "min_available_memory_bytes": MIN_AVAILABLE,
            "ocamlrunparam": os.environ.get("OCAMLRUNPARAM"),
        })
        records = []
        for item, model in jobs:
            print(f"CHECK {item['id']}", flush=True)
            result = execute(item, model, tool, tool_hash, batch)
            records.append(result)
            write_json(batch / "guard_checks.json", [record["guard_check"] for record in records])
            counts = Counter(record["status"] for record in records)
            write_json(batch / "results.json", {
                "records": records, "counts": {status: counts[status] for status in STATUSES},
                "diagnostic_counts": dict(Counter(r.get("diagnostic") for r in records if r.get("diagnostic"))),
                "finished_utc": utc_now() if len(records) == len(jobs) else None,
            })
            wall = result["wall_seconds"]
            timing = f"{wall:.3f} s" if wall is not None else "not launched"
            print(f"DONE {item['id']} {result['status']} {timing} {result['reason']}", flush=True)


if __name__ == "__main__":
    main()
