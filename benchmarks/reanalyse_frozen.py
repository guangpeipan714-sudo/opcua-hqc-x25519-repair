"""Reanalyse run-level Read latency and token-labelled Read samples."""

import csv
import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path


WORKSPACE = Path(__file__).resolve().parents[2]
EXPERIMENTS = WORKSPACE / (
    "performance_revision_final_repair_hardened_20261118/campaign_20261119/experiments"
)
ORIGINAL = EXPERIMENTS / "analysis/20261119T070716807106Z"
FOUR = EXPERIMENTS / (
    "paper_four_policy_20261120T031116746330Z/analysis/20261120T033220834672Z"
)
ONE_HOUR = EXPERIMENTS / "raw_data/onehour/duration3600/attempt001/client.stdout"


def paired_t_probability(t, degrees):
    # With t / sqrt(degrees) = tan(theta), the Student-t density is
    # proportional to cos(theta) ** (degrees - 1) on [-pi/2, pi/2].
    def cosine_integral(power, limit):
        if power == 0:
            return limit
        if power == 1:
            return math.sin(limit)
        boundary = math.sin(limit) * math.cos(limit) ** (power - 1) / power
        return boundary + (power - 1) * cosine_integral(power - 2, limit) / power

    angle = math.atan(abs(t) / math.sqrt(degrees))
    return 1 - cosine_integral(degrees - 1, angle) / cosine_integral(degrees - 1, math.pi / 2)


def paired_read(path):
    cells = defaultdict(dict)
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["phase"] == "end_to_end" and row["metric"] == "read_mean_us":
                assert row["condition"] == "default" and row["nested_n"] == "1000"
                assert float(row["success_rate"]) == 1.0
                assert row["replicate"] not in cells[row["policy"]]
                cells[row["policy"]][row["replicate"]] = float(row["value"])
    repair = cells.pop("Hybrid")
    contrasts = []
    for policy, comparator in sorted(cells.items()):
        assert len(repair) == 10 and repair.keys() == comparator.keys()
        differences = [repair[replicate] - comparator[replicate] for replicate in sorted(repair)]
        mean = statistics.mean(differences)
        sd = statistics.stdev(differences)
        se = sd / math.sqrt(len(differences))
        margin = 2.2621571627409915 * se  # 0.975 Student-t quantile, df = 9
        contrasts.append({
            "comparator": policy,
            "paired_runs": len(differences),
            "repair_read_mean_us": statistics.mean(repair.values()),
            "comparator_read_mean_us": statistics.mean(comparator.values()),
            "repair_minus_comparator_us": mean,
            "pointwise_95_ci_us": [mean - margin, mean + margin],
            "dz": mean / sd,
            "two_sided_p": paired_t_probability(mean / se, len(differences) - 1),
        })
    adjusted = 0.0
    for rank, row in enumerate(sorted(contrasts, key=lambda result: result["two_sided_p"])):
        adjusted = min(1.0, max(adjusted, (len(contrasts) - rank) * row["two_sided_p"]))
        row["holm_p_within_campaign"] = adjusted
    return contrasts


def quantile(values, proportion):
    ordered = sorted(values)
    index = (len(ordered) - 1) * proportion
    floor = math.floor(index)
    return ordered[floor] + (ordered[math.ceil(index)] - ordered[floor]) * (index - floor)


def stratify(rows):
    samples = defaultdict(list)
    for policy, run, status, changed, latency in rows:
        assert status == "Good" and changed in (0, 1)
        for name in ("all", "token_changed" if changed else "token_unchanged"):
            samples[policy, run, name].append(latency)
    records = defaultdict(list)
    for (policy, run, name), values in sorted(samples.items()):
        records[policy, name].append({
            "run": run,
            "samples": len(values),
            "mean_us": statistics.mean(values),
            "p50_us": quantile(values, 0.50),
            "p95_us": quantile(values, 0.95),
            "p99_us": quantile(values, 0.99),
        })
    summary = []
    for (policy, name), runs in sorted(records.items()):
        aggregate = {metric: statistics.mean(run[metric] for run in runs)
                     for metric in ("mean_us", "p50_us", "p95_us", "p99_us")}
        summary.append({"policy": policy, "stratum": name, "runs": len(runs),
                        "total_samples": sum(run["samples"] for run in runs),
                        **aggregate, "per_run": runs})
    return summary


def short_reads(path):
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            yield (row["policy"], row["replicate"], row["status"],
                   int(row["token_changed"]), float(row["latency_us"]))


def long_reads(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.startswith("{"):
                row = json.loads(line)
                if row["event"] == "read":
                    yield row["policy"], "onehour", row["status"], row["token_changed"], row["latency_us"]


def main():
    original_metrics, original_stability = [ORIGINAL / name for name in ("case_metrics.csv", "stability_samples.csv")]
    four_metrics, four_stability = [FOUR / name for name in ("case_metrics.csv", "stability_samples.csv")]
    inputs = (original_metrics, original_stability, four_metrics, four_stability, ONE_HOUR)
    result = {
        "input_sha256": {path.relative_to(EXPERIMENTS).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in inputs},
        "paired_mean_read": {"two_policy": paired_read(original_metrics), "four_policy": paired_read(four_metrics)},
        "automatic_renewal": {"two_policy": stratify(short_reads(original_stability)),
                              "four_policy": stratify(short_reads(four_stability)),
                              "one_hour_two_policy": stratify(long_reads(ONE_HOUR))},
    }
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
