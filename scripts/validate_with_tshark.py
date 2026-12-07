"""Compare the analyzer with Wireshark's own numbers, computed by tshark (installed with Wireshark).

Usage:  python scripts/validate_with_tshark.py traces/web_1_ER.pcapng [more captures...]
        (on Windows, add "C:\\Program Files\\Wireshark" to PATH, or pass --tshark <path to tshark.exe>)

For each capture it prints, side by side: packets, bytes, duration, number of TCP and UDP
conversations, and the median handshake RTT (Wireshark field tcp.analysis.ack_rtt on SYN/ACK).
Results are also saved to validation.csv.
"""

import argparse
import statistics
import subprocess
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analyzer.metrics import analyze                      # noqa: E402
from analyzer.reader import read_capture                  # noqa: E402


def tshark_fields(tshark, capture, fields, display_filter=None):
    cmd = [tshark, "-r", str(capture), "-T", "fields", "-E", "separator=\t"]
    if display_filter:
        cmd += ["-Y", display_filter]
    for f in fields:
        cmd += ["-e", f]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    return [line.split("\t") for line in out.splitlines()]


def wireshark_numbers(tshark, capture):
    frames = tshark_fields(tshark, capture, ["frame.time_epoch", "frame.len", "tcp.stream", "udp.stream"])
    # Wireshark 5 also lists pcapng "custom blocks" (e.g. process names written by Npcap) as frames.
    # They are not packets and have no timestamp, so they are left out, as in Capture File Properties.
    frames = [r for r in frames if r[0]]
    times = [float(r[0]) for r in frames]
    rtts = [float(r[0]) * 1000 for r in tshark_fields(
        tshark, capture, ["tcp.analysis.ack_rtt"], "tcp.flags.syn==1 && tcp.flags.ack==1") if r[0]]
    return {
        "packets": len(frames),
        "bytes": sum(int(r[1]) for r in frames),
        "duration_s": round(max(times) - min(times), 6) if times else 0,
        "tcp_flows": len({r[2] for r in frames if r[2]}),
        "udp_flows": len({r[3] for r in frames if len(r) > 3 and r[3]}),
        "handshake_rtt_median_ms": round(statistics.median(rtts), 3) if rtts else None,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("captures", nargs="+", type=Path)
    parser.add_argument("--tshark", default="tshark")
    parser.add_argument("-o", "--output", default="validation.csv")
    args = parser.parse_args()

    rows = []
    for capture in args.captures:
        ours = analyze(read_capture(capture))["summary"]
        ws = wireshark_numbers(args.tshark, capture)
        for metric, ws_value in ws.items():
            tool_value = ours[metric]
            match = (tool_value == ws_value) if metric != "handshake_rtt_median_ms" else (
                tool_value is None and ws_value is None or
                tool_value is not None and ws_value is not None and abs(tool_value - ws_value) < 0.01)
            if metric == "duration_s":
                match = abs(tool_value - ws_value) < 1e-5
            rows.append({"capture": capture.name, "metric": metric, "tool": tool_value,
                         "wireshark": ws_value, "match": "yes" if match else "NO"})
    table = pd.DataFrame(rows)
    table.to_csv(args.output, index=False)
    print(table.to_string(index=False))
    print(f"\n{(table['match'] == 'yes').sum()}/{len(table)} values identical -> {args.output}")


if __name__ == "__main__":
    main()
