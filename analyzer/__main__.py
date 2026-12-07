"""Command line: python -m analyzer <capture.pcapng> -o <output folder>"""

import argparse
import json
import time
from pathlib import Path

from . import plots
from .metrics import analyze
from .reader import read_capture


def main(argv=None):
    parser = argparse.ArgumentParser(description="Network performance summary of a packet capture.")
    parser.add_argument("capture", type=Path, help=".pcap or .pcapng file")
    parser.add_argument("-o", "--output", type=Path, help="output folder (default: results/<capture name>)")
    parser.add_argument("--no-plots", action="store_true", help="skip the PNG figures")
    args = parser.parse_args(argv)

    out = args.output or Path("results") / args.capture.stem
    out.mkdir(parents=True, exist_ok=True)

    start = time.perf_counter()
    df = read_capture(args.capture)
    if df.empty:
        parser.error(f"{args.capture} contains no packets")
    results = analyze(df)

    summary = {"capture": args.capture.name, **results["summary"]}
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    for name in ("protocols", "flows", "rtt", "sizes"):
        results[name].to_csv(out / f"{name}.csv", index=False)
    if not args.no_plots:
        plots.make_all(results, out)

    s = summary
    mbps = (s["avg_throughput_bps"] or 0) / 1e6
    print(f"{s['capture']}: {s['packets']} packets, {s['bytes']} bytes in {s['duration_s']:.1f} s "
          f"-> {mbps:.2f} Mbit/s, {s['tcp_flows']} TCP / {s['udp_flows']} UDP flows, "
          f"QUIC {s['quic_pct_bytes']}% of bytes, median handshake RTT {s['handshake_rtt_median_ms']} ms")
    print(f"Results written to {out} ({time.perf_counter() - start:.1f} s)")


if __name__ == "__main__":
    main()
