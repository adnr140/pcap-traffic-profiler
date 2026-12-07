"""Compare the capture series and produce the final figures and tables of the report.

Usage:  python scripts/compare_series.py data/serie-A data/serie-B -o docs/figures

Each input folder is the output of aggregate.py (it must contain all_captures.csv).
Outputs (in the -o folder):
- summary_by_scenario.csv      : mean and standard deviation of the key metrics, per series and scenario
- fig1_metrics_by_series.png   : the four key metrics per scenario, one bar per series
- fig2_signatures.png          : every capture placed by throughput and packet size
- fig3_protocol_mix.png        : share of bytes carried by TCP, QUIC and other UDP
- classification.txt           : can a capture be recognised from its four metrics? (nearest centroid)
"""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ORDER = ["repos", "web", "streaming", "download", "visio"]
COLORS = {"repos": "#7f7f7f", "web": "#1f77b4", "streaming": "#d62728", "download": "#2ca02c", "visio": "#9467bd"}
SERIES_STYLE = {0: dict(marker="o", hatch=""), 1: dict(marker="^", hatch="//")}
METRICS = [
    ("avg_throughput_mbps", "Average throughput (Mbit/s)", True),
    ("avg_packet_size", "Average packet size (bytes)", False),
    ("udp_pct_bytes", "UDP share of bytes (%)", False),
    ("interarrival_cv", "Inter-arrival CV (std / mean)", True),
]
# Features used to recognise the scenario of a capture (log scale for the ones that span decades).
FEATURES = ["log_throughput", "avg_packet_size", "udp_pct_bytes", "log_cv"]


def load(folders):
    frames = []
    for folder in folders:
        df = pd.read_csv(Path(folder) / "all_captures.csv")
        df["series"] = Path(folder).name
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    df["avg_throughput_mbps"] = df["avg_throughput_bps"] / 1e6
    df["log_throughput"] = np.log10(df["avg_throughput_mbps"])
    df["log_cv"] = np.log10(df["interarrival_cv"])
    df["other_udp_pct_bytes"] = df["udp_pct_bytes"] - df["quic_pct_bytes"]
    df["scenario"] = pd.Categorical(df["scenario"], ORDER, ordered=True)
    return df.sort_values(["series", "scenario"])


def summary_table(df, out):
    cols = ["avg_throughput_mbps", "avg_packet_size", "interarrival_mean_ms", "interarrival_cv",
            "tcp_pct_bytes", "quic_pct_bytes", "udp_pct_bytes", "handshake_rtt_median_ms"]
    table = df.groupby(["series", "scenario"], observed=True)[cols].agg(["mean", "std"])
    table.columns = [f"{c}_{s}" for c, s in table.columns]
    table.round(3).to_csv(out / "summary_by_scenario.csv")
    return table


def fig_metrics(df, out):
    series = sorted(df["series"].unique())
    width = 0.8 / len(series)
    x = np.arange(len(ORDER))
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
    for ax, (col, label, log) in zip(axes.flat, METRICS):
        for i, s in enumerate(series):
            g = df[df["series"] == s].groupby("scenario", observed=False)[col].agg(["mean", "std"]).reindex(ORDER)
            ax.bar(x + (i - (len(series) - 1) / 2) * width, g["mean"], width, yerr=g["std"].fillna(0),
                   capsize=3, color=[COLORS[sc] for sc in ORDER], edgecolor="black", linewidth=0.5,
                   hatch=SERIES_STYLE[i % 2]["hatch"], label=s)
        if col == "interarrival_cv":
            line = ax.axhline(1, color="black", linestyle="--", linewidth=1)
            ax.legend([line], ["Poisson arrivals (CV = 1)"], loc="upper left", fontsize=8)
        if log:
            ax.set_yscale("log")
            label += " - log scale"
        ax.set_xticks(x, ORDER)
        ax.set_title(label)
        ax.grid(axis="y", alpha=0.3, which="both")
    handles = [plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor="black", hatch=SERIES_STYLE[i % 2]["hatch"])
               for i in range(len(series))]
    fig.legend(handles, series, loc="upper right", ncol=len(series))
    fig.suptitle("Key metrics per scenario and series (mean +/- std of 3 captures)")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out / "fig1_metrics_by_series.png", dpi=150)
    plt.close(fig)


def fig_signatures(df, out):
    series = sorted(df["series"].unique())
    fig, ax = plt.subplots(figsize=(8, 5.5))
    for i, s in enumerate(series):
        for sc in ORDER:
            d = df[(df["series"] == s) & (df["scenario"] == sc)]
            ax.scatter(d["avg_throughput_mbps"], d["avg_packet_size"], s=60, color=COLORS[sc],
                       marker=SERIES_STYLE[i % 2]["marker"], edgecolor="black", linewidth=0.5,
                       label=f"{sc} ({s})")
    ax.set_xscale("log")
    ax.set(xlabel="Average throughput (Mbit/s, log scale)", ylabel="Average packet size (bytes)",
           title="Each capture placed by throughput and packet size")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=7, ncol=2, loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "fig2_signatures.png", dpi=150)
    plt.close(fig)


def fig_protocol_mix(df, out):
    g = df.groupby(["scenario", "series"], observed=True)[["tcp_pct_bytes", "quic_pct_bytes", "other_udp_pct_bytes"]].mean()
    g["other"] = (100 - g.sum(axis=1)).clip(lower=0)
    labels = [f"{sc}\n{s}" for sc, s in g.index]
    fig, ax = plt.subplots(figsize=(11, 4.5))
    bottom = np.zeros(len(g))
    for col, name, color in [("tcp_pct_bytes", "TCP", "#1f77b4"), ("quic_pct_bytes", "QUIC (UDP 443)", "#d62728"),
                             ("other_udp_pct_bytes", "Other UDP", "#ff7f0e"), ("other", "Other (ARP, ICMP...)", "#bbbbbb")]:
        ax.bar(labels, g[col], bottom=bottom, label=name, color=color, edgecolor="white")
        bottom += g[col].to_numpy()
    ax.set(ylabel="Share of bytes (%)", ylim=(0, 100), title="Transport mix per scenario and series (mean of 3 captures)")
    ax.legend(loc="upper left", bbox_to_anchor=(1, 1))
    fig.tight_layout()
    fig.savefig(out / "fig3_protocol_mix.png", dpi=150)
    plt.close(fig)


def nearest_centroid(train, test):
    """Predict the scenario of each test capture: the scenario whose mean (centroid) is closest."""
    mu, sd = train[FEATURES].mean(), train[FEATURES].std().replace(0, 1)
    z_train, z_test = (train[FEATURES] - mu) / sd, (test[FEATURES] - mu) / sd   # standardise each feature
    centroids = z_train.groupby(train["scenario"], observed=True).mean()
    dist = ((z_test.to_numpy()[:, None, :] - centroids.to_numpy()[None, :, :]) ** 2).sum(axis=2)
    return centroids.index[dist.argmin(axis=1)]


def classification(df, out):
    lines = ["Recognising the scenario of a capture from 4 metrics (log throughput, average packet size,",
             "UDP share, log inter-arrival CV) with a nearest-centroid rule.", ""]
    # Leave-one-out on all captures: each capture is predicted from all the others.
    hits = []
    for i in df.index:
        pred = nearest_centroid(df.drop(index=i), df.loc[[i]])[0]
        hits.append(pred == df.loc[i, "scenario"])
    lines.append(f"Leave-one-out, all captures: {sum(hits)}/{len(hits)} correct")
    # Train on one series, test on the other: does a signature learnt on one PC work on another?
    series = sorted(df["series"].unique())
    for a in series:
        for b in series:
            if a != b:
                pred = nearest_centroid(df[df["series"] == a], df[df["series"] == b])
                truth = df[df["series"] == b]["scenario"].to_numpy()
                ok = (np.asarray(pred) == truth)
                wrong = [f"{t} -> {p}" for t, p, k in zip(truth, pred, ok) if not k]
                lines.append(f"Learn on {a}, test on {b}: {ok.sum()}/{len(ok)} correct"
                             + (f" (errors: {', '.join(wrong)})" if wrong else ""))
    text = "\n".join(lines)
    (out / "classification.txt").write_text(text + "\n")
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("series", nargs="+", help="folders produced by aggregate.py")
    parser.add_argument("-o", "--output", default="docs/figures")
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    df = load(args.series)
    if df.empty:
        sys.exit("No captures found")
    summary_table(df, out)
    fig_metrics(df, out)
    fig_signatures(df, out)
    fig_protocol_mix(df, out)
    print(classification(df, out))
    print(f"Figures and tables written to {out}")


if __name__ == "__main__":
    main()
