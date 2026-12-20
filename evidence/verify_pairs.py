"""Recompute Table 8 and Eq. (6) and check the offline public vector report.

This read-only check uses the bundled CSVs and Python 3.11+ standard library.
It does not load the measured C library, open a network connection or write data.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean, stdev

HERE = Path(__file__).resolve().parent


def read_json(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def samples(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check_close(actual, expected):
    if not math.isclose(actual, expected, abs_tol=1e-8, rel_tol=1e-10):
        raise ValueError(f"Computed {actual} but expected {expected}")


def category_one():
    saved = read_json("category1/summary.json")
    raw = HERE / "category1/samples.csv"
    assert hashlib.sha256(raw.read_bytes()).hexdigest() == saved["sample_sha256"]
    rows = samples("category1/samples.csv")
    assert len(rows) == 30
    indexed = {(r["algorithm"], int(r["replicate"])): r for r in rows}
    assert len(indexed) == 30
    for r in rows:
        assert r["old_channel"] == r["new_channel"]
        assert r["old_token"] != r["new_token"]
        assert int(r["new_generation"]) == int(r["old_generation"]) + 1
    for metric, original in saved["paired_hqc_minus_mlkem"].items():
        gaps = [float(indexed["HQC-1", i][metric]) - float(indexed["ML-KEM-512", i][metric])
                for i in range(1, 16)]
        mean = fmean(gaps)
        half = 2.1447866879169273 * stdev(gaps) / math.sqrt(15)
        check_close(mean, original["mean"])
        for value, expected in zip([mean - half, mean + half], original["pointwise_95_ci"], strict=True):
            check_close(value, expected)
        print(f"Table 8, {metric}: {mean:.6f} [{mean-half:.6f}, {mean+half:.6f}]")


def paired_reads():
    data = samples("figures/data/onehour.csv")
    runs = read_json("amortization.json")
    assert len(data) == 14412 and len(runs) == 2
    for n, expected in enumerate(runs, 1):
        run = [r for r in data if int(r["run"]) == n]
        keyed = {(r["policy"], int(r["attempt"])): r for r in run}
        assert len(run) == len(keyed) == 7206
        gaps = {0: [], 1: []}
        over = {"Repair": [0, 0], "Basic": [0, 0]}
        for attempt in range(1, 3604):
            repair = keyed["Hybrid", attempt]
            basic = keyed["Basic256Sha256", attempt]
            assert repair["token_changed"] == basic["token_changed"]
            flag = int(repair["token_changed"])
            gaps[flag].append(float(repair["latency_us"]) - float(basic["latency_us"]))
            for key, row in [("Repair", repair), ("Basic", basic)]:
                if float(row["latency_us"]) > 10000:
                    over[key][flag] += 1
        total = len(gaps[0]) + len(gaps[1])
        assert total == expected["pairs"] == 3603 and len(gaps[1]) == expected["switch_pairs"] == 78
        for policy, counts in over.items():
            observed = expected["illustrative_threshold_counts"][policy]
            assert sum(counts) == observed["above_10ms"] and counts[1] == observed["of_which_switches"]
        switch = math.fsum(gaps[1]) / total
        other = math.fsum(gaps[0]) / total
        for key, value in [("switch_gap_us", fmean(gaps[1])), ("other_gap_us", fmean(gaps[0])),
                           ("switch_contribution_us", switch), ("all_gap_us", switch + other),
                           ("reads_per_switch", total / len(gaps[1]))]:
            check_close(value, expected[key])
        print(f"Eq. (6), run {n}: {switch/1000:.6f} + ({other/1000:.6f}) = {(switch+other)/1000:.6f} ms per Read")


def check_public_vectors():
    import kdf_check as ref
    report = read_json("kdf_check.json")
    assert ref.sha256((HERE / "kdf_check.py").read_bytes()) == report["script_sha256"]
    assert report["library_sha256"] == ref.PINNED_SHA256
    assert report["master_fixture"]["hqc_length_bytes"] == report["master_fixture"]["x25519_length_bytes"] == 32
    master = hashlib.shake_256(ref.MASTER + bytes(range(64))).digest(32)
    assert ref.sha256(master) == report["master_fixture"]["public_output_sha256"]
    base = dict(client_nonce=bytes(range(32)), server_nonce=bytes(range(32, 64)),
                channel=42, token=101, generation=1, transcript=bytes(range(64, 96)))
    changes = [{}, {}, {"channel": 43}, {"token": 102}, {"generation": 2},
               {"transcript": bytes(range(65, 97))}, {"client_nonce": bytes(range(1, 33))},
               {"server_nonce": bytes(range(33, 65))}, {}]
    digests = []
    for i, (change, record) in enumerate(zip(changes, report["keyblock_cases"], strict=True)):
        label = ref.S2C if i == 1 else ref.C2S
        context = ref.encode(**(base | change))
        block = hashlib.shake_256(ref.BLOCK + master + ref.prefix(label) + ref.prefix(context)).digest(80)
        assert ref.sha256(block) == record["public_output_sha256"] and record["reference_equal"]
        digests.append(ref.sha256(block))
    assert digests[0] == digests[-1] and len(set(digests)) == 8
    print("Eqs. (2) and (5): public vector digests agree with the saved C results in all nine cases.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable validation.")
    category_one()
    paired_reads()
    check_public_vectors()
