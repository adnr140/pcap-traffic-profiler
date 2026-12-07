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
    """Extract the useful header fields of one packet as a dict."""
    row = dict.fromkeys(COLUMNS)
    row["time"] = float(pkt.time)                       # capture timestamp (s)
    row["length"] = pkt.wirelen or len(pkt)             # frame size on the wire (bytes), as in Wireshark

    if IP in pkt:
        ip = pkt[IP]
        row.update(network="IPv4", src=ip.src, dst=ip.dst)
    elif IPv6 in pkt:
        ip = pkt[IPv6]
        row.update(network="IPv6", src=ip.src, dst=ip.dst)
    elif ARP in pkt:
        row.update(network="ARP", transport="ARP")
        return row
    else:
        row["network"] = "Other"
        return row

    if TCP in pkt:
        tcp = pkt[TCP]
        row.update(transport="TCP", sport=tcp.sport, dport=tcp.dport,
                   flags=str(tcp.flags), seq=tcp.seq, ack=tcp.ack)
    elif UDP in pkt:
        udp = pkt[UDP]
        row.update(transport="UDP", sport=udp.sport, dport=udp.dport)
    elif ICMP in pkt or (row["network"] == "IPv6" and ip.nh == 58):
        row["transport"] = "ICMP"
    else:
        row["transport"] = "Other"
    return row


def read_capture(path):
    """Return a DataFrame with one row per packet, sorted by time."""
    with PcapReader(str(path)) as packets:              # works for .pcap and .pcapng
        rows = [packet_to_row(pkt) for pkt in packets]
    df = pd.DataFrame(rows, columns=COLUMNS)
    # Ports and TCP numbers are integers; "Int64" keeps them as integers even when some rows are empty.
    for col in ("sport", "dport", "seq", "ack"):
        df[col] = df[col].astype("Int64")
    return df.sort_values("time", kind="stable").reset_index(drop=True)
