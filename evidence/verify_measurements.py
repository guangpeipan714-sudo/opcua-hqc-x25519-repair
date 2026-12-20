"""Check the follow-up measurements without a server or any third-party packages.

Use Python 3.11+ from the extracted evidence tree. This script does not write
to the measurement files. It reports the within-run statistics in the paper.
"""
import csv
from collections import Counter
import hashlib
import itertools
import json
import math
from pathlib import Path
import random
from statistics import fmean, stdev

HERE = Path(__file__).resolve().parent
DATA = HERE / "figures" / "data"
SWEEP = HERE / "parameter_sweep"
HQC = "HQC-1"
ALGS = (HQC, "ML-KEM-512", "ML-KEM-768", "ML-KEM-1024")


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


def quantile(values, q):
    ordered = sorted(values)
    index = (len(ordered) - 1) * q
    lo, hi = math.floor(index), math.ceil(index)
    return ordered[lo] + (index - lo) * (ordered[hi] - ordered[lo])


def sweep():
    summary = json.loads((SWEEP / "summary.json").read_text())
    for name, field in [("parameter_sweep.py", "script_sha256"),
                        ("parameter_sweep/samples.csv", "sample_sha256")]:
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == summary[field]
    rows = records(SWEEP / "samples.csv")
    assert len(rows) == 96
    groups = []
    for n in range(1, 25):
        block = sorted([r for r in rows if int(r["replicate"]) == n],
                       key=lambda r: int(r["within_block"]))
        assert [int(r["within_block"]) for r in block] == [1, 2, 3, 4]
        groups.append({r["algorithm"]: r for r in block})
    assert Counter(map(tuple, groups)) == Counter(itertools.permutations(ALGS))
    for idx in range(4):
        assert Counter(tuple(g)[idx] for g in groups) == Counter({a: 6 for a in ALGS})
    for r in rows:
        assert r["old_channel"] == r["new_channel"]
        assert r["old_token"] != r["new_token"]
        assert int(r["old_generation"]) + 1 == int(r["new_generation"])
        assert float(r["first_post_renew_read_us"]) > 0
        for direction in ["request", "response"]:
            assert r["issue_" + direction + "_bytes"] == r["renew_" + direction + "_bytes"]
    for alg in ALGS:
        cases = [g[alg] for g in groups]
        opn = {int(r["issue_request_bytes"]) + int(r["issue_response_bytes"]) for r in cases}
        assert len(opn) == 1
        times = [float(r["renew_ms"]) for r in cases]
        print(alg, "OPN bytes, OPEN mean, renewal mean, range", opn.pop(),
              *(round(x, 6) for x in (fmean(float(r["channel_open_ms"]) for r in cases),
                                      fmean(times), min(times), max(times))))
        if alg == HQC:
            continue
        for metric in ["renew_ms", "first_post_renew_read_us"]:
            diffs = [float(g[HQC][metric]) - float(g[alg][metric]) for g in groups]
            delta = fmean(diffs)
            margin = stdev(diffs) * 2.0686576104190406 / math.sqrt(len(groups))
            calculated = [delta, delta - margin, delta + margin]
            target = summary["paired_hqc_minus_mlkem"][metric][alg]
            expected = [target["mean"], *target["pointwise_95_ci"]]
            assert all(abs(x - y) < 1e-6 for x, y in zip(calculated, expected))
            print("  HQC minus", alg, metric, "mean and 95% CI", *[round(x, 5) for x in calculated])


def one_hour(run, rows):
    def series(name):
        return {int(r["attempt"]): (float(r["latency_us"]) / 1000, int(r["token_changed"]))
                for r in rows if r["policy"] == name and int(r["run"]) == run}
    b, h = series("Basic256Sha256"), series("Hybrid")
    assert set(b) == set(h) == set(range(1, 3604))
    sw = [i for i in sorted(b) if b[i][1]]
    assert sw == [i for i in sorted(h) if h[i][1]] and len(sw) == 78
    gaps = {i: h[i][0] - b[i][0] for i in b}
    assert max(x for x, flag in b.values()) < 4
    assert max(x for x, flag in h.values() if not flag) < 4
    assert min(x for x, flag in h.values() if flag) > 13
    p99 = quantile([v[0] for v in h.values()], .99)
    assert sum(h[i][0] > p99 for i in sw) == 37
    for policy, data in [("Basic", b), ("Repair", h)]:
        for flag in [None, 0, 1]:
            x = [value for value, state in data.values() if flag is None or state == flag]
            print(run, policy, "switch", flag, "n", len(x), "ms min mean p50 p95 p99 max",
                  *[round(y, 6) for y in (min(x), fmean(x), quantile(x, .5),
                                        quantile(x, .95), quantile(x, .99), max(x))])
    print("All switch pairs, per-Read contribution, all pairs (ms)",
          *(round(y, 6) for y in (fmean(gaps[i] for i in sw),
                                 sum(gaps[i] for i in sw) / len(b), fmean(gaps.values()))))
    # Each complete cycle starts at a switch and ends before the next.
    # The switch mean uses exactly the first observation in each such cycle.
    assert sw[-1] - sw[0] == 3542
    complete = [gaps[i] for i in sw[:-1]]
    rng = random.Random(20261201)
    means = []
    for _ in range(2000):
        sample = []
        while len(sample) < len(complete):
            start = rng.randrange(len(complete) - 2)
            sample.extend(complete[start:start + 3])
        means.append(fmean(sample[:len(complete)]))
    print("Complete cycles, switch mean and bootstrap interval (ms)",
          len(complete), *(round(x, 6) for x in [fmean(complete), quantile(means, .025),
                                               quantile(means, .975)]))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable validation.")
    sweep()
    long_rows = records(DATA / "onehour.csv")
    assert len(long_rows) == 14412
    for run in (1, 2):
        one_hour(run, long_rows)
