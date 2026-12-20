"""Measure HQC-128 and all three ML-KEM parameter sets in isolated copies of the Repair OPC UA loopback harness."""

import argparse
import csv
import hashlib
import json
import os
import platform
import random
from itertools import permutations
import re
import shutil
import signal
import socket
import statistics
import subprocess
import tempfile
import time
from pathlib import Path


REPOSITORY = Path(os.environ.get("REPAIR_REPO","源码与复现")).resolve()
PORT = 15974
HOST = "127.0.0.1"
ENDPOINT = f"opc.tcp://{HOST}:{PORT}"
SEED = 20261217
REPLICATES = 24
WARMUP = 2
URI_PREFIX = "urn:open62541:SecurityPolicy#"


def replace_once(path, before, after):
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError(f"Could not identify a single source insertion in {path}")
    path.write_text(text.replace(before, after))


def stage_variant(target, algorithm):
    source = target / "source"
    benchmarks = target / "benchmarks"
    shutil.copytree(REPOSITORY / "source", source, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    shutil.copytree(REPOSITORY / "benchmarks", benchmarks)
    if algorithm.startswith("ML-KEM-"):
        size = algorithm.rsplit("-",1)[1]
        assert size in ("512","768","1024")
        hybrid = source / "plugins/crypto/hybrid"
        kem = hybrid / "hybrid_kem.c"
        kem_text = kem.read_text()
        first = kem_text.index("#if defined(OQS_KEM_alg_hqc_128)")
        last = kem_text.index("#endif", first) + len("#endif")
        kem_text = (kem_text[:first] + f"#define HYBRID_HQC_ALGORITHM OQS_KEM_alg_ml_kem_{size}" + kem_text[last:])
        kem.write_text(kem_text.replace("HQC128-X25519", f"MLKEM{size}-X25519"))
        for header in [hybrid / "ua_securitypolicy_hybrid.h",
                       source / "plugins/include/open62541/plugin/securitypolicy_default.h"]:
            text = header.read_text()
            assert text.count("HQC128X25519Basic256Sha256V2") == 2
            header.write_text(text.replace("HQC128X25519Basic256Sha256V2", f"MLKEM{size}X25519Basic256Sha256V2"))

    secure_channel = source / "src/ua_securechannel.c"
    replace_once(secure_channel, '#include "ua_securechannel.h"', '#include <stdio.h>\n#include "ua_securechannel.h"')
    replace_once(secure_channel, "    buf.length = encryptedLength;\n", """    buf.length = encryptedLength;
    const UA_String measurementUri = UA_STRING(UA_SECURITY_POLICY_HYBRID_URI);
    if(UA_String_equal(&sp->policyUri, &measurementUri)) {
        const char *kind = contentType == &UA_TYPES[UA_TYPES_OPENSECURECHANNELREQUEST]
            ? "request" : "response";
        size_t headerLength = (size_t)buf.data[4] | (size_t)buf.data[5] << 8 |
            (size_t)buf.data[6] << 16 | (size_t)buf.data[7] << 24;
        printf("MEASURE_OPN,%s,%s,%zu,%zu\\n", UA_SECURITY_POLICY_HYBRID_URI,
               kind, buf.length, headerLength);
    }
""")
    replace_once(benchmarks / "benchmark_common.h", "opc.tcp://127.0.0.1:15870", ENDPOINT)


def execute(command, log):
    with log.open("wb") as stream:
        try:
            subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=True)
        except subprocess.CalledProcessError:
            print(log.read_text(errors="replace")[-7000:], flush=True)
            raise


def build_variant(target, oqs_include, oqs_library, certificates):
    library_build = target / "library-build"
    install = target / "install"
    execute(["cmake", "-S", str(target / "source"), "-B", str(library_build),
             "-DCMAKE_BUILD_TYPE=Release", f"-DCMAKE_INSTALL_PREFIX={install}", "-DOPEN62541_VERSION=v1.4.14",
             "-DBUILD_SHARED_LIBS=ON", "-DUA_ENABLE_ENCRYPTION=OPENSSL", "-DUA_ENABLE_HYBRID_SECURITYPOLICY=ON",
             "-DUA_NAMESPACE_ZERO=REDUCED", "-DUA_MULTITHREADING=100", "-DUA_LOGLEVEL=100",
             "-DUA_BUILD_EXAMPLES=OFF", "-DUA_BUILD_UNIT_TESTS=OFF", f"-DOQS_INCLUDE_DIR={oqs_include}",
             f"-DOQS_LIBRARY={oqs_library}",
             "-DCMAKE_C_FLAGS=-DUA_HYBRID_REPLAY_PERSISTENCE=1 -DUA_HYBRID_REPLAY_DIAGNOSTICS=1"],
            target / "library-configure.log")
    execute(["cmake", "--build", str(library_build), "--parallel", "4"], target / "library-build.log")
    execute(["cmake", "--install", str(library_build)], target / "library-install.log")
    binaries = target / "benchmark-build"
    execute(["cmake", "-S", str(target / "benchmarks"), "-B", str(binaries), "-DCMAKE_BUILD_TYPE=Release",
             f"-DOPEN62541_HYBRID_INSTALL={install}", f"-DOPEN62541_SOURCE={target / 'source'}",
             f"-DOPEN62541_BINARY={library_build}", f"-DBENCHMARK_CERT_DIR={certificates}",
             f"-DCMAKE_C_FLAGS=-DBENCHMARK_PORT={PORT}"], target / "benchmark-configure.log")
    execute(["cmake", "--build", str(binaries), "--parallel", "4", "--target",
             "benchmark_server", "handshake_wire_client", "renewal_benchmark_client"], target / "benchmark-build.log")
    return binaries, install / "lib/libopen62541.so.1.4.14"


def wait_until_ready(server):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError(f"Benchmark server exited with status {server.returncode}")
        try:
            with socket.create_connection((HOST, PORT), timeout=0.1):
                return
        except OSError:
            time.sleep(0.02)
    raise TimeoutError("Benchmark server did not start")


def opn_lengths(lines, expected_uri, kind, expected_count):
    matching = [line.split(",")[1:] for line in lines.splitlines() if line.startswith("MEASURE_OPN,")]
    if len(matching) != expected_count:
        raise ValueError(f"Expected {expected_count} {kind} OPN records, got {matching}")
    lengths = []
    for uri, direction, buffer_length, header_length in matching:
        if uri != expected_uri or direction != kind or buffer_length != header_length:
            raise ValueError(f"Invalid OPN size record: {uri}, {direction}, {buffer_length}, {header_length}")
        lengths.append(int(buffer_length))
    return lengths


def measure(binaries, library, run_dir, algorithm, replicate, within_block):
    run_dir.mkdir(mode=0o700)
    identity = "HQC128" if algorithm == "HQC-1" else algorithm.replace("-", "")
    uri = f"{URI_PREFIX}{identity}X25519Basic256Sha256V2"
    environment = {**os.environ, "UA_HYBRID_REPLAY_CACHE_FILE": str(run_dir / "replay.db")}
    for key in ("LD_PRELOAD", "LD_LIBRARY_PATH"):
        environment.pop(key, None)
    log = run_dir / "server.log"
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind((HOST, PORT))
    with log.open("wb") as server_output:
        with subprocess.Popen([str(binaries / "benchmark_server")], stdout=server_output,
                              stderr=subprocess.STDOUT, env=environment) as server:
            try:
                wait_until_ready(server)
                maps = (Path("/proc") / str(server.pid) / "maps").read_text()
                if str(library) not in maps:
                    raise RuntimeError("Server does not map the benchmark library")
                connect = subprocess.run([str(binaries / "handshake_wire_client"), "Hybrid", ENDPOINT, str(replicate)],
                                         capture_output=True, text=True, check=True, timeout=15, env=environment)
                renew = subprocess.run([str(binaries / "renewal_benchmark_client"), "Hybrid", "1", "1000"],
                                       capture_output=True, text=True, check=True, timeout=15, env=environment)
            except subprocess.CalledProcessError as error:
                print(error.stdout, error.stderr, flush=True)
                raise
            finally:
                if server.poll() is None:
                    server.send_signal(signal.SIGINT)
                    try:
                        server.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        server.kill()
    if server.returncode != 0:
        raise RuntimeError(log.read_text(errors="replace"))
    client_issue = opn_lengths(connect.stdout, uri, "request", 1)[0]
    client_renew_issue, client_renew = opn_lengths(renew.stdout, uri, "request", 2)
    server_issue, server_renew_issue, server_renew = opn_lengths(log.read_text(), uri, "response", 3)
    if (client_issue, server_issue) != (client_renew_issue, server_renew_issue):
        raise ValueError("The two ISSUE controls produced different OPN sizes")
    connect_values = next(line.split(",") for line in connect.stdout.splitlines() if line.endswith(",GOOD"))
    renew_values = next(line.split(",") for line in renew.stdout.splitlines() if line.startswith("RENEWAL_SAMPLE,"))
    renew_timing = next(line.split(",") for line in renew.stdout.splitlines() if line.startswith("RENEWAL_TIMING,"))
    assert connect_values[:2] == [str(replicate), "Hybrid"] and len(connect_values) == 6
    if (renew_values[4] != "Good" or renew_values[6] != renew_values[7]
            or renew_values[8] == renew_values[9] or int(renew_values[11]) <= int(renew_values[10])
            or renew_values[12:15] != ["Good"] * 3):
        raise ValueError(f"Invalid renewal record: {renew_values}")
    return {"algorithm": algorithm, "replicate": replicate, "within_block": within_block,
            "issue_request_bytes": client_issue, "issue_response_bytes": server_issue,
            "renew_request_bytes": client_renew, "renew_response_bytes": server_renew,
            "channel_open_ms": float(connect_values[2]), "session_activation_ms": float(connect_values[3]),
            "full_connect_ms": float(connect_values[4]), "renew_ms": float(renew_values[3]),
            "first_post_renew_read_us": float(renew_timing[8]), "old_channel": int(renew_values[6]),
            "new_channel": int(renew_values[7]), "old_token": int(renew_values[8]), "new_token": int(renew_values[9]),
            "old_generation": int(renew_values[10]), "new_generation": int(renew_values[11])}


def sha256(path):
    return hashlib.file_digest(path.open("rb"), "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oqs-build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    output = arguments.output.resolve()
    if output.exists():
        parser.error(f"Output directory already exists: {output}")
    include = arguments.oqs_build.resolve() / "include"
    archive = arguments.oqs_build.resolve() / "lib/liboqs.a"
    settings = (include / "oqs/oqsconfig.h").read_text()
    if not re.search(r"^#define OQS_ENABLE_KEM_hqc_(1|128) 1$", settings, re.M) or not all(re.search(
            rf"^#define OQS_ENABLE_KEM_ml_kem_{size} 1$", settings, re.M) for size in (512,768,1024)):
        parser.error("HQC-1 and the three ML-KEM parameter sets must be enabled in the same liboqs build")
    cpu = next(line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    randomizer = random.Random(SEED)
    algorithms = ("HQC-1", "ML-KEM-512", "ML-KEM-768", "ML-KEM-1024")
    design = list(permutations(algorithms))
    assert len(design)==REPLICATES
    randomizer.shuffle(design)
    warmup = [randomizer.sample(algorithms, len(algorithms)) for _ in range(WARMUP)]
    output.mkdir()
    records = []
    with tempfile.TemporaryDirectory(prefix="repair-kem-benchmark-") as temp:
        work = Path(temp)
        certificates = work / "certs"
        execute(["python3", str(REPOSITORY / "benchmarks/generate_test_certs.py"), str(certificates)],
                work / "certificates.log")
        binaries = {}
        libraries = {}
        for algorithm in algorithms:
            print(f"Building {algorithm}", flush=True)
            target = work / algorithm
            stage_variant(target, algorithm)
            binaries[algorithm], libraries[algorithm] = build_variant(target, include, archive, certificates)

        for block in range(1 - WARMUP, REPLICATES + 1):
            order = design[block-1] if block>0 else warmup[block+WARMUP-1]
            print(f"Running block {block}: {', '.join(order)}", flush=True)
            for position, algorithm in enumerate(order, 1):
                result = measure(binaries[algorithm], libraries[algorithm], work / f"{block}_{algorithm}",
                                 algorithm, block, position)
                if block > 0:
                    records.append(result)
                    with (output / "samples.csv").open("w", newline="") as stream:
                        writer = csv.DictWriter(stream, fieldnames=result.keys())
                        writer.writeheader()
                        writer.writerows(records)

        metrics = ("issue_request_bytes", "issue_response_bytes", "renew_request_bytes", "renew_response_bytes",
                   "channel_open_ms", "session_activation_ms", "full_connect_ms", "renew_ms", "first_post_renew_read_us")
        summary = {}
        for algorithm in algorithms:
            rows = [row for row in records if row["algorithm"] == algorithm]
            assert len(rows) == REPLICATES
            summary[algorithm] = {metric: {stat: function(row[metric] for row in rows)
                                           for stat, function in (("mean", statistics.mean), ("median", statistics.median),
                                                                  ("min", min), ("max", max))}
                                  for metric in metrics}
        differences = {}
        for metric in metrics:
            by_oqs = {algorithm: {row["replicate"]: row[metric] for row in records if row["algorithm"] == algorithm}
                      for algorithm in algorithms}
            differences[metric] = {}
            for comparator in algorithms[1:]:
                deltas = [by_oqs["HQC-1"][block] - by_oqs[comparator][block]
                          for block in range(1, REPLICATES + 1)]
                mean = statistics.mean(deltas)
                margin = 2.0686576104190406 * statistics.stdev(deltas) / (REPLICATES ** 0.5)  # df=23
                differences[metric][comparator] = {"mean": mean, "pointwise_95_ci": [mean-margin,mean+margin]}
        report = {"order_design": "one of each permutation, shuffled between complete blocks",
                  "script_sha256":sha256(Path(__file__)), "replicate_blocks": REPLICATES, "warmup_blocks": WARMUP, "order_seed": SEED, "endpoint": ENDPOINT,
                  "platform": platform.platform(), "cpu": cpu, "logical_cpus": os.cpu_count(),
                  "cpufreq_visible": Path("/sys/devices/system/cpu/cpu0/cpufreq").exists(),
                  "compiler": subprocess.check_output(["cc", "--version"], text=True).splitlines()[0],
                  "openssl": subprocess.check_output(["openssl", "version"], text=True).strip(),
                  "liboqs_git_revision": subprocess.check_output(["git", "-C", str(arguments.oqs_build.resolve().parent),
                                                                  "rev-parse", "HEAD"], text=True).strip(),
                  "liboqs_archive_sha256": sha256(archive), "variant_library_sha256": {alg: sha256(lib) for alg, lib in libraries.items()},
                  "sample_sha256": sha256(output / "samples.csv"), "summary": summary, "paired_hqc_minus_mlkem": differences}
        (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
