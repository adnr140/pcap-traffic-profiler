"""pcap-traffic-profiler: turn a packet capture into a network performance summary.

Modules
-------
reader   : read a .pcap / .pcapng file into a table (one row per packet)
metrics  : compute the summary, protocol mix, flows, handshake RTTs and size histogram
plots    : draw the four figures
__main__ : command-line entry point (python -m analyzer <capture> -o <folder>)
"""

__version__ = "1.0.0"
