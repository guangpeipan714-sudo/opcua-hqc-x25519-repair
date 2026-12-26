"""Check steady Read comparisons and switch-stratified latencies offline (Python 3.11+)."""
import csv
import math
from pathlib import Path
from statistics import fmean, quantiles, stdev

HERE = Path(__file__).resolve().parent
PLOTS = HERE / "plotdata"


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def two_sided_p9(t):
    """Two-sided Student t probability for the ten paired run means (9 df)."""
    # With t = 3 tan(theta), the density in theta is proportional to cos(theta)^8.
    def area(theta):
        value = theta
        for k in (2, 4, 6, 8):
            value = (math.sin(theta) * math.cos(theta)**(k - 1) + (k - 1) * value) / k
        return value

    return 1 - area(math.atan(abs(t) / 3)) / area(math.pi / 2)


def steady_reads():
    rows = records(PLOTS / "section_6_4_steady_read.csv")
    values = {(r["policy"], r["replicate"]): float(r["read_mean_us"]) for r in rows}
    replicates = [f"r{i:03d}" for i in range(1, 11)]
    baselines = ("Basic", "AES-128", "AES-256")
    assert len(rows) == len(values) == 40
    assert all(int(r["reads_per_run"]) == 1000 for r in rows)
    assert set(values) == {(p, i) for p in (*baselines, "Repair") for i in replicates}
    critical = 2.2621571628540993
    assert math.isclose(two_sided_p9(critical), .05, abs_tol=1e-10)
    results = {}
    for policy in baselines:
        diffs = [values["Repair", i] - values[policy, i] for i in replicates]
        delta, se = fmean(diffs), stdev(diffs) / math.sqrt(len(diffs))
        results[policy] = (delta, delta - critical * se, delta + critical * se,
                           two_sided_p9(delta / se))

    adjusted = {}
    highest = 0.0
    for rank, name in enumerate(sorted(results, key=lambda k: results[k][-1])):
        highest = max(highest, (len(results) - rank) * results[name][-1])
        adjusted[name] = min(highest, 1.0)
    expected = {"Basic": (-2.614, -5.963, .735, .222),
                "AES-128": (3.035, -2.763, 8.833, .267),
                "AES-256": (3.671, -.292, 7.635, .197)}
    print("Repair minus baseline (us), mean, pointwise 95% CI, raw p, Holm p")
    for policy, (delta, lo, hi, p) in results.items():
        print(policy, *(round(v, 9) for v in (delta, lo, hi, p, adjusted[policy])))
        assert tuple(round(v, 3) for v in (delta, lo, hi, adjusted[policy])) == expected[policy]


def latency(row):
    return float(row["latency_us"]) / 1000, int(row["token_changed"])


def repair_percentiles(label, samples, expected):
    ordinary = [ms for ms, flag in samples if flag == 0]
    switches = [ms for ms, flag in samples if flag == 1]
    assert len(ordinary) + len(switches) == len(samples)
    assert max(ordinary) < min(switches)
    cuts = quantiles(ordinary + switches, n=100, method="inclusive")
    p95, p99 = cuts[94], cuts[98]
    assert (len(samples), len(switches), round(p95, 3), round(p99, 3)) == expected
    print(label, "Repair switches / Reads", len(switches), "/", len(samples),
          "P95, P99, max ordinary, min switch (ms)",
          *(round(v, 6) for v in (p95, p99, max(ordinary), min(switches))))


def switch_reads():
    short = records(PLOTS / "Fig12_automatic_renewal.csv")
    repair = [latency(r) for r in short if r["policy"] == "Repair"]
    repair_percentiles("Short pooled", repair, (1755, 114, 14.936, 16.191))
    long = records(HERE / "figures" / "data" / "onehour.csv")
    assert len(long) == 14412
    for run, p95, p99, gaps in [(1, .282, 14.961, (-.153, 13.058, .133)),
                                (2, .317, 15.440, (-.155, 13.240, .135))]:
        def series(policy):
            return {int(r["attempt"]): latency(r) for r in long
                    if r["policy"] == policy and int(r["run"]) == run}

        basic, hybrid = series("Basic256Sha256"), series("Hybrid")
        assert set(basic) == set(hybrid) == set(range(1, 3604))
        assert all(basic[i][1] == hybrid[i][1] for i in basic)
        repair_percentiles(f"Hour {run}", hybrid.values(), (3603, 78, p95, p99))
        diffs = {i: hybrid[i][0] - basic[i][0] for i in basic}
        means = [fmean(diffs[i] for i in diffs if hybrid[i][1] == flag) for flag in (0, 1)]
        means.append(fmean(diffs.values()))
        assert tuple(round(v, 3) for v in means) == gaps
        print("Repair minus Basic (ms), no switch, switch, all pairs",
              *(round(v, 6) for v in means))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable validation.")
    steady_reads()
    switch_reads()
