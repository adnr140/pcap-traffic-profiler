"""Tests on a small fake capture whose answers are known in advance.

The fake capture (2 seconds) contains:
- one TCP connection to port 443: SYN at t=0, SYN/ACK at t=0.020 (RTT = 20 ms), ACK, 2 data packets
- 3 QUIC packets (UDP port 443) of one connection
- 1 DNS query and its answer (UDP port 53)
"""

import json

import pytest
from scapy.all import IP, TCP, UDP, Ether, Raw, wrpcap

from analyzer.__main__ import main
from analyzer.metrics import analyze
from analyzer.reader import read_capture

CLIENT, SERVER, DNS = "192.168.1.10", "93.184.216.34", "192.168.1.1"


def pkt(t, layer, payload=0):
    p = Ether() / IP(src=layer[0], dst=layer[1]) / layer[2] / Raw(b"x" * payload)
    p.time = t
    return p


@pytest.fixture(scope="module")
def capture(tmp_path_factory):
    syn = TCP(sport=50000, dport=443, flags="S", seq=1000)
    synack = TCP(sport=443, dport=50000, flags="SA", seq=5000, ack=1001)
    packets = [
        pkt(0.000, (CLIENT, SERVER, syn)),
        pkt(0.020, (SERVER, CLIENT, synack)),
        pkt(0.021, (CLIENT, SERVER, TCP(sport=50000, dport=443, flags="A", seq=1001, ack=5001))),
        pkt(0.100, (CLIENT, SERVER, TCP(sport=50000, dport=443, flags="PA", seq=1001, ack=5001)), 100),
        pkt(0.200, (SERVER, CLIENT, TCP(sport=443, dport=50000, flags="PA", seq=5001, ack=1101)), 1000),
        pkt(0.500, (CLIENT, SERVER, UDP(sport=51000, dport=443)), 1200),
        pkt(0.600, (SERVER, CLIENT, UDP(sport=443, dport=51000)), 1200),
        pkt(0.700, (CLIENT, SERVER, UDP(sport=51000, dport=443)), 1200),
        pkt(1.000, (CLIENT, DNS, UDP(sport=52000, dport=53)), 30),
        pkt(2.000, (DNS, CLIENT, UDP(sport=53, dport=52000)), 60),
    ]
    path = tmp_path_factory.mktemp("cap") / "fake.pcap"
    wrpcap(str(path), packets)
    expected_bytes = sum(len(p) for p in packets)
    return path, expected_bytes


@pytest.fixture(scope="module")
def results(capture):
    return analyze(read_capture(capture[0]))


def test_summary_counts_and_throughput(capture, results):
    s = results["summary"]
    assert s["packets"] == 10
    assert s["bytes"] == capture[1]
    assert s["duration_s"] == pytest.approx(2.0)
    assert s["avg_throughput_bps"] == pytest.approx(capture[1] * 8 / 2.0, rel=1e-3)   # x 8: bytes -> bits
    assert s["interarrival_mean_ms"] == pytest.approx(2000 / 9, rel=1e-3)             # 9 gaps over 2 s


def test_protocols_by_port(results):
    table = results["protocols"].set_index("protocol")
    assert set(table.index) == {"HTTPS", "QUIC", "DNS"}
    assert table.loc["QUIC", "packets"] == 3
    assert table["pct_bytes"].sum() == pytest.approx(100, abs=0.05)


def test_flows_group_both_directions(results):
    flows = results["flows"]
    assert (flows["transport"] == "TCP").sum() == 1
    assert (flows["transport"] == "UDP").sum() == 2        # one QUIC flow, one DNS flow
    tcp = flows[flows["transport"] == "TCP"].iloc[0]
    assert tcp["packets"] == 5                            # client->server and server->client together


def test_handshake_rtt(results):
    rtt = results["rtt"]
    assert len(rtt) == 1
    assert rtt.iloc[0]["rtt_ms"] == pytest.approx(20.0, abs=0.01)
    assert rtt.iloc[0]["client"] == f"{CLIENT}:50000"


def test_command_line_writes_all_outputs(capture, tmp_path):
    main([str(capture[0]), "-o", str(tmp_path)])
    for name in ["summary.json", "protocols.csv", "flows.csv", "rtt.csv", "sizes.csv",
                 "throughput.png", "packet_sizes.png", "interarrival_cdf.png", "protocols.png"]:
        assert (tmp_path / name).exists(), name
    summary = json.loads((tmp_path / "summary.json").read_text())
    assert summary["handshake_rtt_median_ms"] == pytest.approx(20.0, abs=0.01)
