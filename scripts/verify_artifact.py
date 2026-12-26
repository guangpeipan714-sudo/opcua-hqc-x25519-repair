"""Verify recorded artifacts and recalculate the reported statistics offline."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def check_hash(path: Path, expected: str) -> None:
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"SHA-256 mismatch for {path.relative_to(ROOT)}")


def check_files() -> None:
    seen = set()
    for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        path = ROOT / name
        if name in seen or not path.resolve().is_relative_to(ROOT):
            raise ValueError(f"Invalid manifest path: {name}")
        seen.add(name)
        check_hash(path, expected)

    source = json.loads((ROOT / "source-files.json").read_bytes())
    inputs = {"source/" + item["path"]: item["sha256"] for item in source["files"]}
    if inputs.keys() != {name for name in seen if name.startswith("source/")}:
        raise ValueError("The two source manifests disagree")
    for name, digest in inputs.items():
        check_hash(ROOT / name, digest)
    print(f"Checked {len(seen)} files, including {len(inputs)} source inputs.", flush=True)


def check_models() -> None:
    directory = ROOT / "evidence" / "replicated"
    manifest = json.loads((directory / "manifest.json").read_bytes())
    queries = manifest["queries"]
    if [q["id"] for q in queries] != [f"Q{i:02d}" for i in range(1, 18)]:
        raise ValueError("Expected one record for each of Q01 through Q17")
    for query in queries:
        check_hash(ROOT / "formal" / query["base"], query["original_sha256"])
        check_hash(directory / (query["id"] + ".pv"), query["model_sha256"])
        check_hash(directory / (query["id"] + ".log"), query["log_sha256"])

    results = ROOT / "evidence" / "composition" / "results"
    report = json.loads((results / "verification.json").read_bytes())
    check_hash(results.parent / "verify.py", report["script_sha256"])
    for name, run in report["runs"].items():
        check_hash(results / (name + ".pv"), run["model_sha256"])
        check_hash(results / (name + ".log"), run["log_sha256"])
    print("Matched 17 query records and the Q08 composition records to their files.", flush=True)


def main() -> None:
    if sys.version_info < (3, 11) or not __debug__:
        sys.exit("Use Python 3.11 or later with assertions enabled.")
    check_files()
    check_models()
    for script in ("verify_pairs.py", "verify_measurements.py",
                   "verify_read_stats.py", "verify_tables.py"):
        subprocess.run([sys.executable, "-E", "-B", str(ROOT / "evidence" / script)],
                       cwd=ROOT, check=True)
    print("All offline checks passed.")


if __name__ == "__main__":
    main()
