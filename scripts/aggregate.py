"""Gather the summary.json of every analysed capture into one table and one comparison figure.

Usage:  python scripts/aggregate.py results
Each sub-folder of `results` must be named <scenario>_<repetition>_<initials>,
for example streaming_2_ER (the name of the capture file without .pcapng).

Outputs (written in the results folder):
- all_captures.csv : one row per capture
- by_scenario.csv  : mean and standard deviation per scenario
- comparison.png   : the four key metrics per scenario, mean +/- standard deviation
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

LOG_SCALE = {"avg_throughput_mbps", "interarrival_mean_ms"}
ORDER = ["repos", "web", "streaming", "download", "visio"]
METRICS = {
    "avg_throughput_mbps": "Average throughput (Mbit/s)",
    "avg_packet_size": "Average packet size (bytes)",
    "interarrival_mean_ms": "Mean inter-arrival (ms)",
    "quic_pct_bytes": "QUIC share of bytes (%)",
}


def load(results_dir):
    rows = []
    for summary_file in sorted(Path(results_dir).glob("*/summary.json")):
        row = json.loads(summary_file.read_text())
        parts = summary_file.parent.name.split("_")
        row["scenario"] = parts[0]
        row["repetition"] = parts[1] if len(parts) > 1 else ""
        row["initials"] = parts[2] if len(parts) > 2 else ""
        row["avg_throughput_mbps"] = (row["avg_throughput_bps"] or 0) / 1e6
        rows.append(row)
    return pd.DataFrame(rows)


def main(results_dir):
    df = load(results_dir)
    if df.empty:
        sys.exit(f"No */summary.json found in {results_dir}")
    out = Path(results_dir)
    df.to_csv(out / "all_captures.csv", index=False)

    scenarios = [s for s in ORDER if s in set(df["scenario"])] + \
                sorted(set(df["scenario"]) - set(ORDER))
    numeric = df.select_dtypes("number").columns
    stats = df.groupby("scenario")[list(numeric)].agg(["mean", "std", "count"]).reindex(scenarios)
    stats.columns = [f"{m}_{s}" for m, s in stats.columns]
    stats.round(3).to_csv(out / "by_scenario.csv")

    fig, axes = plt.subplots(2, 2, figsize=(10, 7))
    for ax, (col, label) in zip(axes.flat, METRICS.items()):
        g = df.groupby("scenario")[col].agg(["mean", "std"]).reindex(scenarios)
        ax.bar(g.index, g["mean"], yerr=g["std"].fillna(0), capsize=4)
        if col in LOG_SCALE:                    # values span several orders of magnitude
            ax.set_yscale("log")
            label += " - log scale"
        ax.set_title(label)
        ax.grid(axis="y", alpha=0.3)
    fig.suptitle(f"Traffic characteristics per scenario ({len(df)} captures, mean +/- std)")
    fig.tight_layout()
    fig.savefig(out / "comparison.png", dpi=150)
    print(f"{len(df)} captures -> {out / 'all_captures.csv'}, {out / 'by_scenario.csv'}, {out / 'comparison.png'}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results")
