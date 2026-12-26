"""Plot the four-policy connection runs and individual operation timings.

Python 3.11+ and Matplotlib 3.7+.
Run e.g. python plot_opening.py evidence/plotdata figures
The positional arguments are the CSV directory and the output directory.
"""
import argparse
import csv
from math import isfinite, sqrt
from pathlib import Path
from statistics import fmean, stdev

import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import NullLocator

WIDTH = 470  # Width of the manuscript text block in PDF points
POLICIES = ("Basic", "AES-128", "AES-256", "Repair")
PALETTE = ("#646f79", "#0072b2", "#008564", "#cb5100")
INK = "#172f45"
T9 = 2.2621571628540993  # 97.5th percentile, Student t with nine degrees of freedom
OPERATIONS = (
    "HQC-128 key generation", "HQC-128 encapsulation", "HQC-128 decapsulation",
    "X25519 key generation", "X25519 agreement",
    "Encode client envelope", "Decode client envelope", "Encode server envelope",
    "Decode server envelope", "Request digest", "Transcript digest", "Master secret",
    "Client-to-server keys", "Server-to-client keys", "Confirmation MAC",
    "Confirmation key and MAC",
    "AES-256-CBC encryption", "AES-256-CBC decryption", "HMAC generation",
    "HMAC verification", "SHAKE256 expansion", "Timer pair",
)
PANELS = (
    ("(a) Key establishment", 5, "#bc4b0c"),
    ("(b) Message processing, key derivation and confirmation", 11, "#1e69a6"),
    ("(c) Symmetric operations and timer control", 6, "#4d6576"),
)


def load(folder, *choices):
    for choice in choices:
        path = folder / choice
        if path.is_file():
            with path.open(encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))
    raise FileNotFoundError(", ".join(choices))


def grouped(rows, key, id_field, expected, count):
    groups = {name: {} for name in expected}
    for row in rows:
        group = groups[row[key]]
        unit = row[id_field]
        if unit in group:
            raise ValueError(f"Duplicate {id_field} {unit} in {key} {row[key]}")
        group[unit] = row
    if any(len(records) != count for records in groups.values()):
        raise ValueError(f"Expected {count} observations per {key}")
    return groups


def values(records, field):
    sample = [float(r[field]) for r in records.values()]
    if not all(isfinite(x) and x > 0 for x in sample):
        raise ValueError(f"{field} must be finite and strictly positive")
    return sample


def export(fig, output, name):
    fig.canvas.draw()
    if len(fig.axes) > 1:
        bounds = [a.get_position().bounds for a in fig.axes]
        if any(abs(x - bounds[0][0]) * WIDTH > .01 or
               abs(w - bounds[0][2]) * WIDTH > .01 for x, _, w, _ in bounds):
            raise RuntimeError("The microbenchmark panels are not aligned")
        # Optional independent geometry audit when the module is installed.
        try:
            from audit_panel_alignment import require_matplotlib_panel_alignment
        except ImportError:
            pass
        else:
            require_matplotlib_panel_alignment(
                fig, panel_ids=list("abc"), column_groups=[list("abc")],
                json_out=output / (name + "_alignment.json"), strict=True)
    for ext in (".pdf", ".svg"):
        fig.savefig(output / (name + ext), facecolor="white")
    fig.savefig(output / (name + ".png"), dpi=600, facecolor="white")
    plt.close(fig)


def opening(folder, output):
    rows = load(folder, "Fig04_connection.csv", "Fig04_05_connection.csv")
    groups = grouped(rows, "policy", "replicate", POLICIES, 10)
    if any(float(r["full_connect_ms"]) < float(r["channel_open_ms"]) for r in rows):
        raise ValueError("Session activation cannot precede channel opening")
    height = 224
    fig = plt.figure(figsize=(WIDTH / 72, height / 72))
    ax = fig.add_axes([42 / WIDTH, 26 / height, 420 / WIDTH, 168 / height])
    ticks = [0, 1]
    fields = ["channel_open_ms", "full_connect_ms"]
    for idx, (policy, color) in enumerate(zip(POLICIES, PALETTE, strict=True)):
        timings = [values(groups[policy], field) for field in fields]
        means = [fmean(t) for t in timings]
        half = [T9 * stdev(t) / sqrt(len(t)) for t in timings]
        centers = [tick + (idx - 1.5) * .207 for tick in ticks]
        ax.bar(centers, means, width=.166, color=color, label=policy,
               yerr=half, error_kw={"ecolor": INK, "elinewidth": 1.1,
                                    "capsize": 3.6, "capthick": 1.1})
        for x, mu, delta in zip(centers, means, half, strict=True):
            ax.annotate(f"{mu:.3f}", xy=(x, mu + delta), xytext=(0, 4.3),
                        textcoords="offset points", va="bottom", ha="center",
                        fontsize=9, color=INK)
    ax.set(xlim=(-.50, 1.50), ylim=(0, 25.5), ylabel="Elapsed time (ms)")
    ax.set_xticks(ticks, ["SecureChannel OPEN", "Full connection"])
    ax.set_yticks([0, 5, 10, 15, 20, 25])
    ax.tick_params(axis="x", length=0, pad=7, labelsize=10.5)
    ax.axvline(.5, color="#c2cfd8", lw=.8, zorder=0)
    ax.legend(ncol=4, loc="lower center", bbox_to_anchor=(.5, 1.025),
              frameon=False, borderaxespad=0, fontsize=10, handlelength=1.55,
              handletextpad=.55, columnspacing=2.3)
    export(fig, output, "Fig04_connection")


def microbenchmark(folder, output):
    rows = load(folder, "Fig05_microbenchmark.csv", "Fig06_microbenchmark.csv")
    groups = grouped(rows, "operation_index", "call", map(str, range(1, 23)), 200)
    height = 394
    fig = plt.figure(figsize=(WIDTH / 72, height / 72))
    left, right = 133, 405
    top, pitch, gap = 374, 12.0, 37.0
    # One row per operation, with common log ticks and identical row pitch.
    fig.text((left + right) / (2 * WIDTH), .974,
             "Operation time (µs, log scale)", ha="center", va="center",
             fontsize=9.6, weight="bold")
    fig.text(.987, .974, "Mean (µs)", ha="right", va="center",
             fontsize=9.2, weight="bold")
    start = 0
    for title, count, color in PANELS:
        bottom = top - count * pitch
        ax = fig.add_axes([left / WIDTH, bottom / height,
                           (right - left) / WIDTH, count * pitch / height])
        ax.set_xscale("log")
        ax.set_xlim(.007, 14000)
        ax.set_ylim(count - .5, -.5)
        ax.set_xticks([.01, .1, 1, 10, 100, 1000, 10000],
                      ["0.01", "0.1", "1", "10", "100", "1,000", "10,000"])
        ax.xaxis.set_minor_locator(NullLocator())
        ax.tick_params(axis="x", labelsize=8.7, length=2.5, pad=2.4)
        ax.set_yticks(range(count), OPERATIONS[start:start + count])
        ax.tick_params(axis="y", labelsize=8.85, length=0, pad=7)
        ax.spines["left"].set_visible(False)
        ax.grid(axis="x", color="#cedbe4", linewidth=.55)
        for pos in range(count):
            samples = values(groups[str(start + pos + 1)], "latency_us")
            lo, mu, hi = min(samples), fmean(samples), max(samples)
            if not ax.get_xlim()[0] < lo <= mu <= hi < ax.get_xlim()[1]:
                raise ValueError("Observed range exceeds the common axis")
            ax.hlines(pos, lo, hi, lw=1.35, color=color)
            ax.vlines([lo, hi], pos - .29, pos + .29, lw=1.05, color=color)
            ax.plot(mu, pos, "o", ms=5.4, color=color, mec="white", mew=.55)
            ax.text((.987 * WIDTH - left) / (right - left), pos, f"{mu:,.3f}",
                    transform=ax.get_yaxis_transform(), fontsize=8.8, color=INK,
                    ha="right", va="center")
        fig.text(.5, (bottom - 23.5) / height, title, color=INK,
                 ha="center", va="center", weight="bold", fontsize=9.35)
        top = bottom - gap
        start += count
    export(fig, output, "Fig05_microbenchmark")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_directory", type=Path)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    args.output_directory.mkdir(parents=True, exist_ok=True)
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
        "font.size": 10, "svg.fonttype": "none", "pdf.fonttype": 42,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#496277", "axes.linewidth": .75, "axes.axisbelow": True,
        "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK,
        "ytick.color": INK, "axes.labelsize": 10.5,
    })
    opening(args.csv_directory, args.output_directory)
    microbenchmark(args.csv_directory, args.output_directory)


if __name__ == "__main__":
    main()

