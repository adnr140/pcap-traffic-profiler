"""The four figures produced for each capture."""

import matplotlib

matplotlib.use("Agg")                     # draw to files, no window needed
import matplotlib.pyplot as plt
import numpy as np

from .metrics import throughput_series


def _save(fig, path):
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_throughput(df, path):
    """Throughput over time, one point per second."""
    series = throughput_series(df) / 1e6
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.plot(series.index, series.values, drawstyle="steps-post")
    ax.set(xlabel="Time since first packet (s)", ylabel="Throughput (Mbit/s)",
           title="Throughput over time (1 s bins)")
    ax.grid(alpha=0.3)
    _save(fig, path)


def plot_packet_sizes(df, path):
    """Histogram of frame sizes."""
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.hist(df["length"], bins=range(0, 1601, 50), edgecolor="white")
    ax.set(xlabel="Frame size (bytes)", ylabel="Packets", title="Packet size distribution")
    ax.grid(alpha=0.3)
    _save(fig, path)


def plot_interarrival_cdf(df, path):
    """Empirical CDF of inter-arrival times, compared with the exponential law of a Poisson process.

    The x axis is logarithmic because inter-arrival times span several orders of magnitude.
    The exponential curve uses the same mean (lambda = 1 / mean), as in lecture 2.
    """
    gaps_ms = np.sort(df["time"].diff().dropna().to_numpy()) * 1000
    fig, ax = plt.subplots(figsize=(7, 3.5))
    if len(gaps_ms):
        positive = gaps_ms[gaps_ms > 0]
        cdf = np.arange(1, len(gaps_ms) + 1) / len(gaps_ms)
        ax.plot(np.maximum(gaps_ms, positive.min() if len(positive) else 1e-3), cdf, label="Measured")
        if len(positive):
            mean = gaps_ms.mean()
            x = np.logspace(np.log10(positive.min()), np.log10(gaps_ms.max()), 200)
            ax.plot(x, 1 - np.exp(-x / mean), "--", label=f"Exponential, same mean ({mean:.2f} ms)")
            ax.set_xscale("log")
        ax.legend()
    ax.set(xlabel="Inter-arrival time (ms, log scale)", ylabel="P(T <= t)",
           title="Inter-arrival time CDF")
    ax.grid(alpha=0.3, which="both")
    _save(fig, path)


def plot_protocols(protocols, path, top=8):
    """Share of bytes per protocol."""
    data = protocols.head(top).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.barh(data["protocol"], data["pct_bytes"])
    for y, v in enumerate(data["pct_bytes"]):
        ax.text(v, y, f" {v:.1f}%", va="center")
    ax.set(xlabel="Share of bytes (%)", title="Protocol mix", xlim=(0, 110))
    _save(fig, path)


def make_all(results, folder):
    df = results["packets"]
    plot_throughput(df, folder / "throughput.png")
    plot_packet_sizes(df, folder / "packet_sizes.png")
    plot_interarrival_cdf(df, folder / "interarrival_cdf.png")
    plot_protocols(results["protocols"], folder / "protocols.png")
