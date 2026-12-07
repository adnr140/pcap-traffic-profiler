"""All the numbers the tool reports, computed from the packet table of reader.py.

Definitions (the same as Wireshark and the course):
- duration          = time of last packet - time of first packet (s)
- throughput        = bytes x 8 / duration (bit/s): x 8 converts bytes to bits
- avg packet size   = bytes / packets
- inter-arrival     = time between two consecutive packets
- arrival rate      = lambda = 1 / mean inter-arrival (packets/s), lecture 2
- handshake RTT     = time between a SYN and the SYN/ACK that answers it (ack = seq + 1)
"""

import numpy as np
import pandas as pd

# Well-known ports -> application protocol. We only look at ports, never at payloads.
TCP_PORTS = {443: "HTTPS", 80: "HTTP", 53: "DNS", 22: "SSH"}
UDP_PORTS = {443: "QUIC", 53: "DNS", 5353: "mDNS", 67: "DHCP", 68: "DHCP",
             546: "DHCPv6", 547: "DHCPv6", 123: "NTP", 1900: "SSDP",
             137: "NetBIOS", 138: "NetBIOS", 5355: "LLMNR"}
STUN_PORTS = range(3478, 3482)       # STUN/TURN, used by video-call apps to set up media
SIZE_BINS = list(range(0, 1601, 100)) + [np.inf]


def label_protocol(transport, sport, dport):
    """Name the application protocol of a packet from its transport and ports."""
    if transport == "TCP":
        table, default = TCP_PORTS, "TCP (other)"
    elif transport == "UDP":
        if sport in STUN_PORTS or dport in STUN_PORTS:
            return "STUN/TURN"
        table, default = UDP_PORTS, "UDP (other)"
    else:
        return transport or "Other"
    # The well-known port is usually the server side; check the smaller port first.
    for port in sorted((sport, dport)):
        if port in table:
            return table[port]
    return default


def add_protocol_column(df):
    df = df.copy()
    df["protocol"] = [label_protocol(t, s, d) for t, s, d in zip(df["transport"], df["sport"], df["dport"])]
    return df


def protocol_table(df):
    """Packets and bytes per application protocol, with percentages."""
    table = df.groupby("protocol").agg(packets=("length", "size"), bytes=("length", "sum"))
    table["pct_packets"] = 100 * table["packets"] / table["packets"].sum()
    table["pct_bytes"] = 100 * table["bytes"] / table["bytes"].sum()
    return table.sort_values("bytes", ascending=False).reset_index().round(2)


def endpoint(ip, port):
    """Write an endpoint as ip:port, with IPv6 addresses in brackets ([2001:db8::1]:443)."""
    return f"[{ip}]:{port}" if ":" in str(ip) else f"{ip}:{port}"


def flow_key(row):
    """Same key for both directions: the two endpoints are sorted."""
    a, b = sorted([endpoint(row.src, row.sport), endpoint(row.dst, row.dport)])
    return row.transport, a, b


def flow_table(df):
    """One row per TCP or UDP conversation (both directions together), as in Wireshark."""
    flows = df[df["transport"].isin(["TCP", "UDP"])].copy()
    if flows.empty:
        return pd.DataFrame(columns=["transport", "endpoint_a", "endpoint_b", "protocol",
                                     "packets", "bytes", "start_s", "duration_s"])
    keys = [flow_key(r) for r in flows.itertuples()]
    flows["transport"], flows["endpoint_a"], flows["endpoint_b"] = zip(*keys)
    t0 = df["time"].min()
    table = flows.groupby(["transport", "endpoint_a", "endpoint_b"]).agg(
        protocol=("protocol", "first"), packets=("length", "size"), bytes=("length", "sum"),
        first=("time", "min"), last=("time", "max"))
    table["start_s"] = (table["first"] - t0).round(6)
    table["duration_s"] = (table["last"] - table["first"]).round(6)
    table = table.drop(columns=["first", "last"]).reset_index()
    return table.sort_values("bytes", ascending=False).reset_index(drop=True)


def handshake_rtts(df):
    """RTT of each TCP three-way handshake: SYN -> SYN/ACK with ack = seq + 1.

    Valid when the capture is taken on the client: the SYN leaves our machine and the
    SYN/ACK comes back, so the gap is one full round trip. One measure per connection.
    If a SYN is retransmitted we keep the last one, like Wireshark's tcp.analysis.ack_rtt.
    """
    tcp = df[df["transport"] == "TCP"]
    pending = {}                                  # (client, server, seq) -> time of SYN
    rows = []
    for p in tcp.itertuples():
        client, server = endpoint(p.src, p.sport), endpoint(p.dst, p.dport)
        flags = p.flags or ""
        if "S" in flags and "A" not in flags:     # SYN from the client
            pending[(client, server, p.seq)] = p.time
        elif "S" in flags and "A" in flags:       # SYN/ACK from the server
            key = (server, client, (p.ack - 1) % 2**32)
            if key in pending:
                syn_time = pending.pop(key)
                rows.append({"client": server, "server": client,
                             "syn_time_s": round(syn_time - df["time"].min(), 6),
                             "rtt_ms": round((p.time - syn_time) * 1000, 3)})
    return pd.DataFrame(rows, columns=["client", "server", "syn_time_s", "rtt_ms"])


def size_histogram(df):
    """Number of packets per 100-byte size class."""
    labels = [f"{lo}-{hi}" for lo, hi in zip(SIZE_BINS[:-2], SIZE_BINS[1:-1])] + [">1600"]
    classes = pd.cut(df["length"], bins=SIZE_BINS, labels=labels, right=False)
    hist = classes.value_counts(sort=False).rename_axis("size_bytes").reset_index(name="packets")
    hist["pct_packets"] = (100 * hist["packets"] / max(len(df), 1)).round(2)
    return hist


def throughput_series(df, step=1.0):
    """Throughput in bit/s for each time slot of `step` seconds since the first packet."""
    if df.empty:
        return pd.Series(dtype=float)
    slot = ((df["time"] - df["time"].min()) // step).astype(int)
    bits = df.groupby(slot)["length"].sum() * 8 / step
    return bits.reindex(range(slot.max() + 1), fill_value=0)


def _pct_bytes(df, mask):
    total = df["length"].sum()
    return round(100 * df.loc[mask, "length"].sum() / total, 2) if total else 0.0


def _r(x, n=3):
    """Round, and turn NaN into None so it is written as null in JSON."""
    return None if x is None or pd.isna(x) else round(float(x), n)


def summary(df, flows, rtts):
    """The headline numbers of one capture."""
    n = len(df)
    total = int(df["length"].sum())
    duration = df["time"].max() - df["time"].min() if n > 1 else 0.0
    gaps = df["time"].diff().dropna()
    mean_gap = gaps.mean() if len(gaps) else np.nan
    series = throughput_series(df)
    return {
        "packets": n,
        "bytes": total,
        "duration_s": _r(duration, 6),
        "avg_throughput_bps": _r(total * 8 / duration if duration > 0 else np.nan, 1),
        "peak_throughput_bps_1s": _r(series.max() if len(series) else np.nan, 1),
        "avg_packet_size": _r(total / n if n else np.nan, 2),
        "median_packet_size": _r(df["length"].median()),
        "interarrival_mean_ms": _r(mean_gap * 1000, 4),
        "interarrival_median_ms": _r(gaps.median() * 1000 if len(gaps) else np.nan, 4),
        # Coefficient of variation = std / mean. Exponential (Poisson) gives 1, fixed spacing gives 0,
        # and > 1 means the traffic is burstier than the Poisson model of lecture 2.
        "interarrival_cv": _r(gaps.std(ddof=0) / mean_gap if mean_gap > 0 else np.nan),
        "arrival_rate_pps": _r(1 / mean_gap if mean_gap > 0 else np.nan, 2),
        "tcp_flows": int((flows["transport"] == "TCP").sum()),
        "udp_flows": int((flows["transport"] == "UDP").sum()),
        "handshakes_measured": len(rtts),
        "handshake_rtt_median_ms": _r(rtts["rtt_ms"].median() if len(rtts) else np.nan),
        "handshake_rtt_mean_ms": _r(rtts["rtt_ms"].mean() if len(rtts) else np.nan),
        "tcp_pct_bytes": _pct_bytes(df, df["transport"] == "TCP"),
        "udp_pct_bytes": _pct_bytes(df, df["transport"] == "UDP"),
        "quic_pct_bytes": _pct_bytes(df, df["protocol"] == "QUIC"),
    }


def analyze(df):
    """Run every computation and return all the result tables."""
    df = add_protocol_column(df)
    flows = flow_table(df)
    rtts = handshake_rtts(df)
    return {
        "packets": df,
        "summary": summary(df, flows, rtts),
        "protocols": protocol_table(df),
        "flows": flows,
        "rtt": rtts,
        "sizes": size_histogram(df),
    }
