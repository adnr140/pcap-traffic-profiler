"""Read a capture file and keep only the fields we need, one row per packet.

We use scapy to decode each packet down to the transport layer (TCP/UDP).
Payloads are never inspected: the tool only looks at headers.
"""

import logging

import pandas as pd
from scapy.all import ARP, ICMP, IP, TCP, UDP, Ether, IPv6, PcapReader, conf
from scapy.layers.l2 import CookedLinux, Loopback

# Decode only the layers we use. Everything above TCP/UDP is left as raw bytes,
# which makes reading several times faster.
logging.getLogger("scapy.runtime").setLevel(logging.ERROR)   # hide scapy warnings
conf.layers.filter([Ether, CookedLinux, Loopback, IP, IPv6, ARP, ICMP, TCP, UDP])

COLUMNS = ["time", "length", "network", "src", "dst", "transport",
           "sport", "dport", "flags", "seq", "ack"]


def packet_to_row(pkt):
    """Extract the useful header fields of one packet, in the order of COLUMNS."""
    time = float(pkt.time)                              # capture timestamp (s)
    length = pkt.wirelen or len(pkt)                    # frame size on the wire (bytes), as in Wireshark
    network = src = dst = transport = sport = dport = flags = seq = ack = None

    if IP in pkt:
        ip = pkt[IP]
        network, src, dst = "IPv4", ip.src, ip.dst
    elif IPv6 in pkt:
        ip = pkt[IPv6]
        network, src, dst = "IPv6", ip.src, ip.dst
    elif ARP in pkt:
        network = transport = "ARP"
    else:
        network = "Other"

    if network in ("IPv4", "IPv6"):
        if TCP in pkt:
            tcp = pkt[TCP]
            transport, sport, dport = "TCP", tcp.sport, tcp.dport
            flags, seq, ack = str(tcp.flags), tcp.seq, tcp.ack
        elif UDP in pkt:
            udp = pkt[UDP]
            transport, sport, dport = "UDP", udp.sport, udp.dport
        elif ICMP in pkt or (network == "IPv6" and ip.nh == 58):
            transport = "ICMP"
        else:
            transport = "Other"
    return (time, length, network, src, dst, transport, sport, dport, flags, seq, ack)


def read_capture(path):
    """Return a DataFrame with one row per packet, sorted by time."""
    with PcapReader(str(path)) as packets:              # works for .pcap and .pcapng
        rows = [packet_to_row(pkt) for pkt in packets]
    df = pd.DataFrame(rows, columns=COLUMNS)
    # Ports and TCP numbers are integers; "Int64" keeps them as integers even when some rows are empty.
    for col in ("sport", "dport", "seq", "ack"):
        df[col] = df[col].astype("Int64")
    return df.sort_values("time", kind="stable").reset_index(drop=True)
