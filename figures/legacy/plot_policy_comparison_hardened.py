#!/usr/bin/env python3
"""Render manuscript figures from frozen-build analysis and the four-policy comparison."""
import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np

EXPERIMENTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_panel_alignment import require_matplotlib_panel_alignment

POLICIES = ("Basic", "Aes128", "Aes256", "Hybrid")
LABELS = dict(zip(POLICIES, (
    "Basic256Sha256", "Aes128_Sha256_RsaOaep", "Aes256_Sha256_RsaPss", "Repair (HQC-128 + X25519)",
)))
TICKS = dict(zip(POLICIES, (
    "Basic256Sha256", "AES-128 / OAEP", "AES-256 / PSS", "Repair",
)))
COLORS = dict(zip(POLICIES, ("#aebbc6", "#75b8bf", "#5986ad", "#1d497a")))
MARKERS = dict(zip(POLICIES, ("o", "^", "s", "D")))
LINE_STYLES = dict(zip(POLICIES, ("--", "-.", ":", "-")))
INK = "#20354a"
GRID = "#b7c2cc"
TEAL, BLUE = "#41b6c4", "#225ea8"
WIDTH_MM = 152
# Paul et al., Fig. 10: 8.524 pt per bar for a 42.620 pt category pitch.
BAR_WIDTH = 0.20
CI = "Mean and repeat-level descriptive 95% interval"

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
    "font.size": 8.4, "axes.labelsize": 8.6, "axes.titlesize": 8.6,
    "xtick.labelsize": 7.6, "ytick.labelsize": 7.8, "legend.fontsize": 7.6,
    "axes.linewidth": 0.65, "axes.edgecolor": INK, "axes.labelcolor": INK,
    "xtick.color": INK, "ytick.color": INK, "text.color": INK,
    "axes.spines.top": True, "axes.spines.right": True, "axes.axisbelow": True,
    "pdf.fonttype": 42, "svg.fonttype": "none", "savefig.dpi": 600,
})

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--analysis", type=Path, required=True)
parser.add_argument("--comparison", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()

def read_csv(directory, name):
    with (directory / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))

original = read_csv(args.analysis, "summary.csv")
comparison = read_csv(args.comparison, "summary.csv")
assert json.loads((args.analysis / "validation.json").read_text(encoding="utf-8-sig"))["status"] == "PASS"
verified = json.loads((args.comparison / "validation.json").read_text(encoding="utf-8-sig"))
assert (verified["status"], verified["performance_coverage"]) == ("PASS", "COMPLETE")
for part in ("PNG", "PDF", "SVG", "qa", "绘图数据"):
    (args.output / part).mkdir(parents=True, exist_ok=True)
notes = []

def dataset(phase, metric, repeats, conditions=1):
    selected = [r for r in comparison if r["phase"] == phase and r["metric"] == metric]
    by_policy = {p: {r["condition"] for r in selected if r["policy"] == p} for p in POLICIES}
    assert {r["policy"] for r in selected} == set(POLICIES)
    assert all(v == by_policy["Basic"] and len(v) == conditions for v in by_policy.values())
    assert len(selected) == len(POLICIES) * conditions and all(int(r["n"]) == repeats for r in selected), (phase, metric)
    return selected, args.comparison, POLICIES

def interval(row):
    mean = float(row["mean"])
    low, high = (float(row[key]) for key in ("ci95_low", "ci95_high"))
    assert np.isfinite([low, mean, high]).all() and low <= mean <= high, row
    return mean - low, high - mean

def figure(height, rows=1, cols=1):
    fig, axes = plt.subplots(rows, cols, figsize=(WIDTH_MM / 25.4, height / 25.4), squeeze=False)
    return fig, axes.ravel()

def style(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, linewidth=0.55, linestyle=(0, (2, 2)))
    ax.tick_params(length=2.5, width=0.65, pad=3)
    if axis == "y":
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5))

def letter(ax, label):
    ax.annotate(label, (0, 1), xycoords="axes fraction", xytext=(0, 8),
                textcoords="offset points", weight="bold", fontsize=9, va="bottom")

def export(fig, name, claim, statistics, source, values, groups=(), panels=1):
    fig.canvas.draw()
    require_matplotlib_panel_alignment(
        fig, json_out=str(args.output / "qa" / f"{name}.alignment.json"),
        require_panel_labels=panels > 1, strict=True, tolerance_pt=1.5,
    )
    fig.savefig(args.output / "PNG" / f"{name}.png", dpi=600, facecolor="white")
    fig.savefig(args.output / "PDF" / f"{name}.pdf")
    fig.savefig(args.output / "SVG" / f"{name}.svg")
    plt.close(fig)
    with (args.output / "绘图数据" / f"{name}.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(values[0]))
        writer.writeheader()
        writer.writerows(values)
    source_file = ("summary.csv" if "metric" in values[0] else
                   "renewal_samples.csv" if "renew_ms" in values[0] else "stability_samples.csv")
    input_file = source / source_file
    notes.append({
        "figure": name, "claim": claim, "statistics": statistics,
        "source": str(input_file.relative_to(EXPERIMENTS)) if input_file.is_relative_to(EXPERIMENTS) else str(Path(source.name) / source_file),
        "policies": [LABELS[p] for p in groups], "plotted_rows": len(values),
    })

def policy_bars(ax, selected, groups, ylabel):
    ordered = [next(r for r in selected if r["policy"] == p) for p in groups]
    means = [float(r["mean"]) for r in ordered]
    errors = np.array([interval(r) for r in ordered]).T
    x = np.arange(len(groups))
    ax.bar(x, means, width=BAR_WIDTH, color=[COLORS[p] for p in groups],
           edgecolor=INK, linewidth=0.5, zorder=2)
    ax.errorbar(x, means, yerr=errors, color=INK, fmt="none", lw=0.85, capsize=3, zorder=3)
    tops = np.array(means) + errors[1]
    ax.set_ylim(0, max(tops) * 1.26)
    ax.set_xticks(x, [TICKS[p] for p in groups])
    ax.set_xlim(-.5, len(groups) - .5)
    ax.set_ylabel(ylabel)
    style(ax)

for name, metric, ylabel, claim in (
    ("Fig04_end_to_end", "full_connect_ms", "Full connection time (ms)", "Client connection through Session activation"),
    ("Fig05_channel_establishment", "sc_connect_to_open_ms", "Connect to channel OPEN (ms)", "Time to OPEN including discovery and TCP"),
):
    selected, source, groups = dataset("end_to_end", metric, 10)
    fig, (ax,) = figure(62)
    fig.subplots_adjust(left=.113, right=.974, bottom=.235, top=.955)
    policy_bars(ax, selected, groups, ylabel)
    export(fig, name, claim, CI + "; ten independent connections per policy", source, selected, groups)

MICRO_GROUPS = (
    ("Key establishment", {
        "hqc_keygen": "HQC-128 key generation",
        "hqc_encaps": "HQC-128 encapsulation",
        "hqc_decaps": "HQC-128 decapsulation",
        "x25519_keygen_single": "X25519 key generation",
        "x25519_shared_secret_single": "X25519 shared secret",
    }),
    ("Handshake processing", {
        "v2_client_envelope_encode": "Client envelope encode",
        "v2_client_envelope_decode": "Client envelope decode",
        "v2_server_envelope_encode": "Server envelope encode",
        "v2_server_envelope_decode": "Server envelope decode",
        "v2_request_sha256": "Request SHA-256",
        "v2_transcript_sha256": "Transcript SHA-256",
        "v2_master_secret": "Master secret derivation",
        "v2_kdf_c2s_124B_to_80B": "Client-to-server KDF",
        "v2_kdf_s2c_124B_to_80B": "Server-to-client KDF",
        "v2_confirmation_hmac_only": "Confirmation HMAC only",
        "v2_serverproof_kconf_and_hmac": "Server proof Kconf + HMAC",
    }),
    ("Symmetric primitives and timer", {
        "aes256cbc_encrypt_1024B": "AES-256-CBC encrypt (1,024 B)",
        "aes256cbc_decrypt_1040B": "AES-256-CBC decrypt (1,040 B)",
        "hmac_sha256_sign_1024B": "HMAC-SHA256 sign (1,024 B)",
        "hmac_sha256_verify_1024B": "HMAC-SHA256 verify (1,024 B)",
        "shake256_64B_to_32B": "SHAKE256 (64 B to 32 B)",
        "timer_pair_overhead": "Timer pair",
    }),
)
micro_keys = {key for _, labels in MICRO_GROUPS for key in labels}
# The manuscript's 22-operation benchmark has no RSA micro-benchmark panels.
micro = {r["condition"]: r for r in original if r["phase"] == "microbench"
         and r["metric"] == "latency_us" and r["condition"] in micro_keys}
assert all(int(row["n"]) == 200 for row in micro.values())
assert set(micro) == {key for _, labels in MICRO_GROUPS for key in labels}
fig, axes = plt.subplots(3, 1, sharex=True, figsize=(WIDTH_MM / 25.4, 146 / 25.4),
                         gridspec_kw={"height_ratios": [len(labels) for _, labels in MICRO_GROUPS]})
fig.subplots_adjust(left=.335, right=.97, bottom=.095, top=.952, hspace=.32)
lo = min(float(r["minimum"]) for r in micro.values())
hi = max(float(r["maximum"]) for r in micro.values())
assert lo > 0
for ax, (title, labels), panel in zip(axes, MICRO_GROUPS, "abc"):
    stats = [micro[key] for key in labels]
    y = np.arange(len(stats))
    center = np.array([float(r["mean"]) for r in stats])
    lower = np.array([float(r["minimum"]) for r in stats])
    upper = np.array([float(r["maximum"]) for r in stats])
    ax.set_xscale("log")
    ax.errorbar(center, y, xerr=[center-lower, upper-center], fmt="o", ms=3.4,
                capsize=2.3, elinewidth=.85, color=BLUE, ecolor="#6e8294")
    ax.set_yticks(y, list(labels.values()), fontsize=7.4)
    ax.set_ylim(len(stats)-.5, -.5)
    ax.set_xlim(10**np.floor(np.log10(lo)), 10**np.ceil(np.log10(hi)))
    ax.set_title(title, loc="left", x=.065, pad=8)
    letter(ax, panel)
    style(ax, "x")
    ax.tick_params(axis="y", length=0)
axes[-1].set_xlabel("Operation time (µs, logarithmic scale)")
export(fig, "Fig06_microbenchmark", "Measured costs of individual operations at distinct execution scopes",
       "Mean and observed minimum–maximum; 200 technical observations per operation after 10 warm-ups; includes timer pair",
       args.analysis, [micro[key] for _, labels in MICRO_GROUPS for key in labels], panels=3)

def policy_legend(fig, handles, groups):
    fig.legend(handles, [LABELS[p] for p in groups], loc="upper center", bbox_to_anchor=(.55, .988),
               frameon=False, ncol=2, columnspacing=2.4, handlelength=2.0)

for phase, metric, name, ylabel, claim, repeats, condition_count in (
    ("payload", "read_mean_us", "Fig07_payload_latency", "Mean Read latency (µs)", "Read cost as payload grows", 8, 8),
    ("payload", "read_throughput_mib_s", "Fig08_payload_throughput", "Useful Read throughput (MiB/s)", "Useful throughput as payload grows", 8, 8),
    ("concurrency", "aggregate_throughput_ops_s", "Fig09_concurrency", "Aggregate throughput (Read/s)", "Read throughput under shared client load", 5, 5),
):
    selected, source, groups = dataset(phase, metric, repeats, condition_count)
    fig, (ax,) = figure(74)
    fig.subplots_adjust(left=.133, right=.974, bottom=.18, top=.797)
    handles = []
    for p in groups:
        values = sorted((r for r in selected if r["policy"] == p), key=lambda r: int(r["condition"]))
        x = [int(r["condition"]) for r in values]
        means = [float(r["mean"]) for r in values]
        errors = np.array([interval(r) for r in values]).T
        handles.append(ax.errorbar(x, means, yerr=errors, color=COLORS[p], marker=MARKERS[p],
                                   linestyle=LINE_STYLES[p], mfc=COLORS[p] if p == "Hybrid" else "white",
                                   mec=INK, mew=.6, ms=4.2, lw=1.2, capsize=2.2, elinewidth=.8))
    ax.set_xscale("log", base=2)
    ticks = ["64 B", "256 B", "1 KiB", "4 KiB", "16 KiB", "64 KiB", "256 KiB", "1 MiB"] if phase == "payload" else x
    ax.set_xticks(x, ticks)
    ax.set_xlabel("ByteString payload" if phase == "payload" else "Concurrent clients")
    ax.set_ylabel(ylabel)
    ax.set_ylim(bottom=0)
    style(ax)
    policy_legend(fig, handles, groups)
    export(fig, name, claim, CI + f"; {repeats} independent runs per condition and policy", source, selected, groups)

def sample_dataset(filename, repeat_count):
    values = read_csv(args.comparison, filename)
    assert {r["policy"] for r in values} == set(POLICIES), filename
    for p in POLICIES:
        assert len({r["replicate"] for r in values if r["policy"] == p}) == repeat_count, (filename, p)
    return values, args.comparison, POLICIES

samples, source, groups = sample_dataset("renewal_samples.csv", 25)
fig, (ax,) = figure(69)
fig.subplots_adjust(left=.115, right=.974, bottom=.225, top=.945)
values = [[float(r["renew_ms"]) for r in samples if r["policy"] == p] for p in groups]
assert all(len(v) == 25 for v in values)
boxes = ax.boxplot(values, tick_labels=[TICKS[p] for p in groups], patch_artist=True, widths=.43,
                   showfliers=False, medianprops={"color": INK, "linewidth": 1.2},
                   whiskerprops={"color": INK, "linewidth": .75},
                   capprops={"color": INK, "linewidth": .75})
for i, (p, v, patch) in enumerate(zip(groups, values, boxes["boxes"]), 1):
    patch.set(facecolor=COLORS[p], edgecolor=INK, alpha=.5)
    offsets = np.array([((j * 13) % 25 - 12) / 70 for j in range(25)])
    ax.scatter(i + offsets, v, color=COLORS[p], edgecolor=INK, linewidth=.3, s=11, alpha=.86, zorder=3)
ax.set_ylabel("Trigger to Token switch (ms)")
ax.set_ylim(bottom=0)
style(ax)
export(fig, "Fig10_renewal_distribution", "Latency spread of explicit SecureChannel renewal",
       "Median, IQR and 1.5× IQR whiskers; every independent observation shown as a dot",
       source, samples, groups)

samples, source, groups = sample_dataset("stability_samples.csv", 3)
fig, axes = figure(99, rows=2, cols=2)
fig.subplots_adjust(left=.115, right=.974, bottom=.177, top=.862, wspace=.32, hspace=.57)
maximum = max(float(r["latency_us"]) for r in samples) / 1000
end_time = max(30, max(float(r["timestamp_s"]) for r in samples))
for ax, p, panel in zip(axes, groups, "abcd"):
    values = [r for r in samples if r["policy"] == p]
    for replicate in sorted({r["replicate"] for r in values}):
        run = [r for r in values if r["replicate"] == replicate]
        x = [float(r["timestamp_s"]) for r in run]
        assert np.all(np.diff(x) >= 0)
        ax.plot(x, [float(r["latency_us"]) / 1000 for r in run], color=COLORS[p], lw=.55, alpha=.72)
    ax.set(xlim=(0, end_time), ylim=(0, maximum*1.08), xticks=[0, 10, 20, 30])
    ax.set_title(LABELS[p], loc="left", x=.10, pad=8)
    style(ax)
    letter(ax, panel)
fig.supylabel("Read latency (ms)", x=.022, fontsize=8.6)
fig.supxlabel("Elapsed time per run (s)", y=.022, fontsize=8.6)
export(fig, "Fig11_automatic_renewal", "Read latency excursions during short automatic renewal",
       "All observed Read attempts, unsmoothed; three 30 s runs per policy; common vertical scale",
       source, samples, groups, panels=len(groups))

requests, source, groups = dataset("wire", "opn_request_bytes", 100)
responses, response_source, response_groups = dataset("wire", "opn_response_bytes", 100)
assert (source, groups) == (response_source, response_groups)
fig, (ax,) = figure(74)
fig.subplots_adjust(left=.133, right=.974, bottom=.19, top=.805)
x = np.arange(len(groups))
for i, (rows, label, color) in enumerate(((requests, "OPN request", TEAL), (responses, "OPN response", BLUE))):
    values = [next(r for r in rows if r["policy"] == p) for p in groups]
    means = np.array([float(r["mean"]) for r in values])
    errors = np.array([interval(r) for r in values]).T
    xx = x + (i - .5) * BAR_WIDTH
    ax.bar(xx, means, width=BAR_WIDTH, color=color, edgecolor=INK, linewidth=.5, label=label,
           zorder=2)
    if np.any(errors):
        ax.errorbar(xx, means, yerr=errors, fmt="none", color=INK, lw=.8, capsize=2, zorder=3)
ax.set_ylim(0, max(float(r["maximum"]) for r in requests + responses) * 1.25)
ax.set_xticks(x, [TICKS[p] for p in groups])
ax.set_xlim(-.5, len(groups) - .5)
ax.set_ylabel("Target OPN size (B)")
ax.yaxis.set_major_formatter("{x:,.0f}")
fig.legend(loc="upper center", ncol=2, bbox_to_anchor=(.55, .963), frameon=True,
           edgecolor=INK, fancybox=False, facecolor="white")
style(ax)
export(fig, "Fig12_opn_wire", "Separate request and response application bytes of the target OPN",
       "Mean over 100 independent connections per policy; repeat-level intervals displayed if nonzero",
       source, requests + responses, groups)

fig, axes = figure(71, cols=2)
fig.subplots_adjust(left=.105, right=.976, bottom=.245, top=.845, wspace=.40)
all_resources = []
for ax, panel, metric, ylabel in zip(axes, "ab",
    ("client_cpu_ms_connect_and_business", "client_sampled_vmhwm_kib"),
    ("Client CPU time (ms)", "Client sampled VmHWM (MiB)")):
    selected, source, groups = dataset("end_to_end", metric, 10)
    if panel == "b":
        raw_values = selected
        selected = [dict(r, metric="client_sampled_vmhwm_mib", unit="MiB", **{
            k: float(r[k])/1024 for k in ("mean", "median", "sd", "minimum", "maximum", "p95", "p99", "ci95_low", "ci95_high")
        }) for r in raw_values]
    policy_bars(ax, selected, groups, ylabel)
    ax.set_xticks(range(len(groups)), [{"Basic": "Basic", "Aes128": "AES-128", "Aes256": "AES-256", "Hybrid": "Repair"}[p]
                                     for p in groups], fontsize=7.1)
    letter(ax, panel)
    all_resources.extend(selected)
export(fig, "Fig13_cpu_memory", "Client CPU time and sampled per-process memory high-water mark",
       CI + "; ten independent runs per policy; post-exec sampled VmHWM through the last observation, converted from KiB to MiB",
       source, all_resources, groups, panels=2)

(args.output / "qa" / "figure_notes.json").write_text(
    json.dumps(notes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
)

