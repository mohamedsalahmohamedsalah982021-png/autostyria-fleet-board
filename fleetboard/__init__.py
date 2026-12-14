"""Read-only local status board for the AutoStyria phBot fleet.

Reads only the plain JSON/text files the plugin writes into the phBot Config
directory and renders one static HTML page. It never writes to, locks, or
opens a phBot file for writing, and it talks to no network.
"""

__version__ = "1.0.1"
