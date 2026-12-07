# pcap-traffic-profiler

Automatic network-traffic analyzer from packet traces (`.pcap` / `.pcapng`).
Final project for the Network course (MESIIN475226, ESILV), group 4, topic 17.

## Research question

Which traffic characteristics (throughput, packet size, inter-arrival time, share of UDP/QUIC)
distinguish web browsing, video streaming, file download and video calls, compared with an idle baseline?

## Installation

Requires Python 3.12 and Wireshark.

```bash
git clone https://github.com/adnr140/pcap-traffic-profiler.git
cd pcap-traffic-profiler
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

## Usage

```bash
python -m analyzer traces/my_capture.pcapng -o results/my_capture
```

Output in `results/my_capture/`: `summary.json`, CSV files (protocols, flows, RTT, sizes) and 4 PNG plots.

## Repository layout

| Path | Content |
| --- | --- |
| `analyzer/` | Analysis tool |
| `tests/` | Unit tests on a synthetic capture with known answers |
| `traces/` | Local captures, **ignored by git** |
| `results/` | Local analysis output, **ignored by git** |
| `docs/figures/` | Final figures used in the report and slides |

## Privacy

Packet captures contain personal traffic. They are never committed: `.gitignore` excludes
`*.pcap`, `*.pcapng`, `traces/` and `results/`. Captures are shared in a private folder instead.

## Team

Group 4, ESILV, December 2026.
