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

Step-by-step guide (in French), with every PowerShell command: **[docs/GUIDE_CAPTURES.md](docs/GUIDE_CAPTURES.md)**.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\capture.ps1 -Initials AR
```

The script records the 15 captures of the protocol (5 scenarios x 3 repetitions, 60 s each) with tshark on
the Wi-Fi interface, keeping only the first 128 bytes of each packet (headers). Before each capture it closes
background apps that would add noise, starts the activity itself (web pages, YouTube video, Ubuntu ISO
download) and saves `<scenario>_<n>_<initials>.pcapng` in `C:\captures`. Existing captures are skipped.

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

### 4. Compare two series of captures

```bash
python scripts/compare_series.py data/serie-A data/serie-B -o docs/figures
```

Each folder must contain the `all_captures.csv` written by `aggregate.py`. The script writes
`summary_by_scenario.csv`, three figures and `classification.txt` (see below).

## Results

Per-capture results (without IP addresses) are in [`data/`](data/). Series A: 15 captures, Windows 11 laptop,
home Wi-Fi (802.11ac), 7 December 2026.

| Scenario | Throughput (Mbit/s) | Avg packet size (bytes) | UDP share of bytes | Inter-arrival CV |
| --- | --- | --- | --- | --- |
| repos (idle) | 0.007 | 423 | 56 % | 2.9 |
| web | 2.29 | 1018 | 56 % | 19.7 |
| streaming | 8.71 | 1087 | 98 % | 31.6 |
| download | 413 | 1441 | 0 % | 16.2 |
| visio | 2.08 | 910 | 99.5 % | 1.8 |

Mean of 3 repetitions. Validation: 90/90 values identical to Wireshark
([`validation_wireshark.csv`](data/serie-A/validation_wireshark.csv)).

Capture conditions to keep in mind: the streaming video started with an ad; the video call used Jitsi Meet
(PC on Wi-Fi + phone); `flows.csv` and `rtt.csv` are not published because they contain IP addresses.

Series B: 15 captures with the same script on a second Windows 11 laptop (Intel Wi-Fi 6E AX211) and another
home Wi-Fi network (802.11ax, 6 GHz band, link at 2.4 Gbit/s), 7 December 2026.

| Scenario | Throughput (Mbit/s) | Avg packet size (bytes) | UDP share of bytes | Inter-arrival CV |
| --- | --- | --- | --- | --- |
| repos (idle) | 0.007 | 231 | 49 % | 2.3 |
| web | 1.94 | 1045 | 45 % | 16.7 |
| streaming | 10.2 | 1121 | 98 % | 29.7 |
| download | 883 | 1341 | 0 % | 209 |
| visio | 1.56 | 677 | 99.3 % | 1.2 |

Mean of 3 repetitions. Validation: 90/90 values identical to Wireshark
([`validation_wireshark.csv`](data/serie-B/validation_wireshark.csv)).

Capture conditions of series B:

- Receive Segment Coalescing (RSC) was turned off on the Wi-Fi card (`Disable-NetAdapterRsc -Name "Wi-Fi"`,
  administrator PowerShell) for repos, web, streaming and download. With RSC on, Windows merges received TCP
  segments into frames of up to 64 KB before Npcap sees them: byte counts stay right, but packet counts, packet
  sizes and inter-arrival times are wrong (22 % of frames above 1600 bytes in a download). A first set of these
  12 captures, taken with RSC on, was discarded for this reason.
- The 3 visio captures were taken with RSC on. RSC only merges TCP segments and these captures are 99 % UDP
  (0.07 % of frames above 1600 bytes).
- Large Send Offload was left on: frames sent by the laptop over TCP can still exceed 1514 bytes (about 1 % of
  frames in web captures, 0 to 2 frames per idle capture, under 0.1 % in streaming, download and visio).
- In the video calls, almost all bytes go to a single external address on a non-standard UDP port, so they are
  labelled `UDP (other)` and the QUIC share is 0.3 %, against 81 % in series A where the call went over UDP port 443.

### Comparison of the two series

Figures in [`docs/figures/`](docs/figures/), table in
[`summary_by_scenario.csv`](docs/figures/summary_by_scenario.csv) (mean and standard deviation of 3 captures).

![Key metrics per scenario and series](docs/figures/fig1_metrics_by_series.png)

![Each capture placed by throughput and packet size](docs/figures/fig2_signatures.png)

![Transport mix per scenario and series](docs/figures/fig3_protocol_mix.png)

**Can the scenario be recognised from the metrics alone?** Each capture is described by 4 numbers
(log of throughput, average packet size, UDP share of bytes, log of inter-arrival CV), scaled to mean 0 and
standard deviation 1, and given the scenario whose mean point is the nearest (nearest centroid).

| Test | Correct |
| --- | --- |
| Leave-one-out on the 30 captures | 30 / 30 |
| Learn on series A, test on series B | 15 / 15 |
| Learn on series B, test on series A | 15 / 15 |

With only 3 captures per scenario and series, this shows that the five scenarios are far apart, not that the
rule would work on any traffic.

What changes between the two series:

| Metric | Series A | Series B | Explanation |
| --- | --- | --- | --- |
| Download throughput | 413 Mbit/s | 883 Mbit/s | Faster Wi-Fi link (Wi-Fi 6E, 2.4 Gbit/s) and access network in series B |
| Download inter-arrival CV | 16 | 209 | At 883 Mbit/s the mean gap is 0.012 ms, so the pauses between bursts of back-to-back frames are huge compared with the mean |
| Visio packet size | 910 bytes | 677 bytes | Different call (devices, cameras, relay); throughput is also lower, 1.6 against 2.1 Mbit/s |
| Visio QUIC share | 81 % | 0.3 % | The relay used UDP 443 in series A and another UDP port in series B (port-based labels) |
| Idle packet size | 423 bytes | 231 bytes | Different background services on each laptop |
| Median handshake RTT (web, streaming) | 5 ms | 12 ms | Different access networks and servers |

What stays the same: the order of throughputs (idle << web ≈ visio < streaming << download), streaming and
visio above 97 % UDP, download 100 % TCP, and visio the only scenario with a CV close to 1 (1.8 and 1.2).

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

**Limits.** Port-based labels can be wrong: the Jitsi video call uses STUN/TURN on UDP port 443 and is
therefore counted as QUIC (Wireshark decodes it as STUN). The handshake RTT is the full round trip only when the capture is taken on the client,
and there is one measure per connection. scapy reads about 8,000 packets per second, so very large captures are slow.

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
| `scripts/compare_series.py` | Comparison of two series, final figures and scenario recognition |
| `traces/`, `results/` | Local captures and outputs, **ignored by git** |
| `scripts/capture.ps1` | Automatic captures on Windows |
| `data/` | Published results (no raw captures, no IP addresses) |
| `docs/GUIDE_CAPTURES.md` | Step-by-step guide to reproduce the captures |
| `docs/figures/` | Final figures used in the report and slides |

## Privacy

Packet captures contain personal traffic. They are never committed: `.gitignore` excludes
`*.pcap`, `*.pcapng`, `traces/` and `results/`. Captures are shared in a private folder instead.
