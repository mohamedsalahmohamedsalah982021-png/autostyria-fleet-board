#!/usr/bin/env python3
"""Convenience launcher: python3 run_board.py --config-dir <phBot Config>"""

import sys

from fleetboard.cli import main

if __name__ == "__main__":
    sys.exit(main())
