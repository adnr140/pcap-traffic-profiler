# pcap-traffic-profiler

Automatic network-traffic analyzer from packet traces (`.pcap` / `.pcapng`).
Final project for the Network course (MESIIN475226, ESILV), topic 17.

The tool reads a capture file and produces a network performance summary: protocol mix,
flows, throughput, packet sizes, inter-arrival times and TCP handshake RTTs, with four plots.
Its outputs are checked against Wireshark (see [Validation](#validation-against-wireshark)).

## Research question

Which traffic characteristics (throughput, packet size, inter-arrival time, share of UDP/QUIC)
distinguish web browsing, video streaming, file download and video calls, compared with an idle baseline?

## Installation

Requires Python 3.12 or later. Wireshark is needed to make captures and to run the validation script.

```bash
git clone https://github.com/adnr140/pcap-traffic-profiler.git
cd pcap-traffic-profiler
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest              # expected: 5 passed
```

## Usage

### 0. Make the captures (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\capture.ps1 -Initials AR
```

The script records the 15 captures of the protocol (5 scenarios x 3 repetitions, 60 s each) with
tshark on the Wi-Fi interface. Before each capture it closes background apps that would add noise,
then it starts the activity itself (web pages, YouTube video, Ubuntu ISO download) and saves
`<scenario>_<n>_<initials>.pcapng` in `C:\captures`. Existing captures are skipped, so it can be resumed.

### 1. Analyse one capture

```bash
python -m analyzer traces/streaming_1_AR.pcapng -o results/streaming_1_AR
```

Output folder:

| File | Content |
| --- | --- |
| `summary.json` | Headline numbers (table below) |
| `protocols.csv` | Packets and bytes per protocol, with percentages |
| `flows.csv` | One row per TCP/UDP conversation (both directions together) |
| `rtt.csv` | One RTT per TCP handshake |
| `sizes.csv` | Number of packets per 100-byte size class |
| `throughput.png` | Throughput over time, 1 s bins |
| `packet_sizes.png` | Packet size histogram |
| `interarrival_cdf.png` | CDF of inter-arrival times, with the exponential law of the same mean |
| `protocols.png` | Share of bytes per protocol |

### 2. Compare all captures

```bash
python scripts/aggregate.py results
```

Result folders must be named `<scenario>_<repetition>_<initials>` (for example `web_2_AR`).
The script writes `all_captures.csv` (one row per capture), `by_scenario.csv` (mean and standard
deviation per scenario) and `comparison.png` (the four key metrics per scenario).

### 3. Validation against Wireshark

```bash
python scripts/validate_with_tshark.py traces/*.pcapng
```

`tshark` comes with Wireshark (on Windows: `C:\Program Files\Wireshark\tshark.exe`, use `--tshark <path>`
if it is not in the PATH). For each capture the script compares packets, bytes, duration, TCP and UDP
conversations and the median handshake RTT (`tcp.analysis.ack_rtt`) and writes `validation.csv`.

## Metrics

| Field of `summary.json` | Definition |
| --- | --- |
| `packets`, `bytes` | Number of frames and sum of their on-the-wire length |
| `duration_s` | Last timestamp minus first timestamp |
| `avg_throughput_bps` | bytes x 8 / duration (x 8 converts bytes to bits) |
| `peak_throughput_bps_1s` | Highest throughput over a 1 s bin |
| `avg_packet_size`, `median_packet_size` | bytes / packets, and the median frame size |
| `interarrival_mean_ms`, `interarrival_median_ms` | Time between consecutive packets |
| `arrival_rate_pps` | lambda = 1 / mean inter-arrival |
| `interarrival_cv` | Standard deviation / mean of inter-arrivals: 1 for a Poisson process (exponential inter-arrivals), 0 for evenly spaced packets, above 1 for bursty traffic |
| `tcp_flows`, `udp_flows` | Number of conversations; both directions share one key (sorted endpoints) |
| `handshake_rtt_median_ms` | Median time between a SYN and the SYN/ACK that answers it (ack = seq + 1) |
| `tcp_pct_bytes`, `udp_pct_bytes`, `quic_pct_bytes` | Share of bytes; QUIC = UDP port 443 |

Protocols are recognised by well-known ports only (TCP 443 = HTTPS, UDP 443 = QUIC, 53 = DNS,
3478-3481 = STUN/TURN...). Payloads are never inspected.

**Limits.** The handshake RTT is the full round trip only when the capture is taken on the client,
and there is one measure per connection. Port-based labels can be wrong for applications using
non-standard ports. scapy reads about 8,000 packets per second, so very large captures are slow.

## Code layout

| Path | Content |
| --- | --- |
| `analyzer/reader.py` | Reads the capture, one row per packet (time, size, addresses, ports, TCP flags) |
| `analyzer/metrics.py` | Summary, protocol mix, flows, handshake RTTs, size histogram |
| `analyzer/plots.py` | The four figures |
| `analyzer/__main__.py` | Command line |
| `tests/` | Unit tests on a synthetic capture with known answers |
| `scripts/aggregate.py` | Table and figure comparing all captures |
| `scripts/validate_with_tshark.py` | Comparison with Wireshark's numbers |
| `traces/`, `results/` | Local captures and outputs, **ignored by git** |
| `docs/figures/` | Final figures used in the report and slides |

## Privacy

Packet captures contain personal traffic. They are never committed: `.gitignore` excludes
`*.pcap`, `*.pcapng`, `traces/` and `results/`. Captures are shared in a private folder instead.
