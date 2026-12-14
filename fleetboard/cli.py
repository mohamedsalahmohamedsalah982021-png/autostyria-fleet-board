"""Command line entry point: read a Config folder once, write one HTML file."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any, Dict, Optional

from . import constants as C
from . import model as M
from .build import build_board, redact_board
from .render import render_html


def _parse_now(raw: Optional[str]) -> Optional[float]:
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        pass
    try:
        from datetime import datetime
        return datetime.fromisoformat(raw).timestamp()
    except ValueError:
        raise SystemExit("--now must be epoch seconds or an ISO timestamp, got: %r" % raw)


def board_to_dict(board: M.Board) -> Dict[str, Any]:
    return {
        "generated_at": board.now,
        "config_dir": board.config_dir,
        "plugin_version": C.PLUGIN_VERSION,
        "roster": {
            "total": board.expected_total,
            "farm": board.expected_farm,
            "accounts": [row.as_dict() for row in board.roster],
        },
        "counts": board.counts(),
        "commands": {
            "switch": board.switch_command.as_dict(board.now) if board.switch_command else None,
            "reload": board.reload_command.as_dict(board.now) if board.reload_command else None,
        },
        "summaries": [s.as_dict() for s in board.summaries],
        "schedule_mode": board.schedule_mode,
        "job_schedule": board.job_schedule.as_dict() if board.job_schedule else None,
        "redacted": board.redacted,
        "main_profile": board.main_profile,
        "lamp": {"enabled": board.lamp_enabled, "window": board.lamp_window},
        "sources": [ref.as_dict() for ref in board.sources],
        "problems": list(board.problems),
        "windows": {
            "fleet_status_active_sec": C.FLEET_STATUS_ACTIVE_WINDOW_SEC,
            "lamp_status_fresh_sec": C.LAMP_STATUS_FRESH_SEC,
            "switch_command_max_age_sec": C.SWITCH_COMMAND_MAX_AGE_SEC,
        },
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="fleetboard",
        description="Render a read-only status board for an AutoStyria phBot fleet.",
    )
    parser.add_argument(
        "--config-dir", required=True,
        help="The phBot Config folder that holds <Server>_<Char>.N.json profiles.",
    )
    parser.add_argument(
        "--out", default="fleet-board.html",
        help="Where to write the HTML page (default: fleet-board.html).",
    )
    parser.add_argument(
        "--json", dest="json_out", default=None,
        help="Also write the parsed board as JSON to this path.",
    )
    parser.add_argument(
        "--now", default=None,
        help="Treat this moment as 'now' (epoch seconds or ISO 8601). For tests and replays.",
    )
    parser.add_argument(
        "--title", default="AutoStyria fleet board",
        help="Page title.",
    )
    parser.add_argument(
        "--redact", action="store_true",
        help="Replace every character and server name with a generic label, for sharing.",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Print nothing on success.",
    )
    args = parser.parse_args(argv)

    now = _parse_now(args.now)
    config_dir = os.path.abspath(os.path.expanduser(args.config_dir))
    if not os.path.isdir(config_dir):
        sys.stderr.write("fleetboard: not a directory: %s\n" % config_dir)
        return 2

    board = build_board(config_dir, now=now)
    if args.redact:
        redact_board(board)
    page = render_html(board, title=args.title)

    out_path = os.path.abspath(os.path.expanduser(args.out))
    parent = os.path.dirname(out_path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(page)

    if args.json_out:
        json_path = os.path.abspath(os.path.expanduser(args.json_out))
        with open(json_path, "w", encoding="utf-8") as fh:
            json.dump(board_to_dict(board), fh, indent=2, ensure_ascii=False, sort_keys=False)

    if not args.quiet:
        counts = board.counts()
        sys.stdout.write(
            "wrote %s\n  %d accounts (%d farm, %d stall) | done %d | working %d | "
            "failed %d | skipped %d | stale %d\n"
            % (out_path, counts["total"], counts["farm"], counts["stall"], counts["done"],
               counts["working"], counts["failed"], counts["skipped"], counts["stale"])
        )
        for problem in board.problems:
            sys.stdout.write("  note: %s\n" % problem)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
