"""Build a synthetic phBot Config folder that reproduces the documented shapes.

Every payload below is written exactly as the plugin writes it:

  AutoStyria_FleetStatus/<char>.json        FleetStatusTracker.report (L3666-3696)
      {char, op, cmd_id, target, status, step, detail, ts}
  AutoStyria_LampStatus/<char>.json         GenieLampEngine._publish_status (L5281-5311)
      {char, party_key, level, quest_state, state, script, date, ts}
  AutoStyria_SwitchCommand.json             broadcast_switch (L3932-3938)
      {command_id, target, issued_at, initiator, schedule_key}
  AutoStyria_ReloadCommand.json             broadcast_reload (L4404-4408)
      {command_id, issued_at, initiator}
  AutoStyria/AutoStyria_<Srv>_<Char>.json   SaveStyriaConfigIfJoined (L4886-4910)
  AutoParty_ScheduleMode.txt                "summer" / "winter" / "auto_dst"
  AutoStyria_MainProfile.txt                "N" / "Job"
  AutoStyria_LampConfig.json                _write_cfg (L5097-5112)

Nothing here is executed by the board; it is only read.
"""

from __future__ import annotations

import json
import os
import time
from typing import Dict, List, Optional

# The two broadcast ids used below are plain epoch-milliseconds, the shape the
# plugin builds at L3925: cmd_id = max(int(now * 1000), last_processed + 1).
NEW_CMD = 1765500000000
OLD_CMD = 1765490000000
RELOAD_CMD = 1765400000000

FARM = [
    ("Alpha", "Job"), ("Hotel", "J"), ("Delta", "Job"), ("Foxtrot", "Job"),
    ("Echo", "Job"), ("Charlie", "Job"), ("Golf", "Job"), ("India", "Job"),
    ("Bravo", "Job"),
]
STALL = ["Stall1", "Stall2"]


def _write(path: str, text: str) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _write_json(path: str, payload) -> None:
    _write(path, json.dumps(payload, ensure_ascii=False))


def _fleet(char: str, op: str, cmd_id: int, target: str, status: str,
           step: str = "", detail: str = "", ts: float = 0.0) -> Dict:
    return {
        "char": char, "op": op, "cmd_id": cmd_id, "target": target,
        "status": status, "step": step, "detail": detail, "ts": round(ts, 2),
    }


def _lamp(char: str, party: str, level: int, quest: str, state: str,
          script: str, date: str, ts: float) -> Dict:
    return {
        "char": char, "party_key": party, "level": level, "quest_state": quest,
        "state": state, "script": script, "date": date, "ts": round(ts, 2),
    }


def build_fixture_dir(root: str, now: Optional[float] = None) -> str:
    """Create the fixture tree under *root* and return the Config dir path."""
    now = time.time() if now is None else float(now)
    cfg = os.path.join(root, "Config")
    fleet_dir = os.path.join(cfg, "AutoStyria_FleetStatus")
    lamp_dir = os.path.join(cfg, "AutoStyria_LampStatus")
    styria_dir = os.path.join(cfg, "AutoStyria")
    for path in (cfg, fleet_dir, lamp_dir, styria_dir):
        os.makedirs(path, exist_ok=True)

    today = time.strftime("%Y-%m-%d", time.localtime(now))
    yesterday = time.strftime("%Y-%m-%d", time.localtime(now - 86400))

    # --- roster: .N.json for every account, .Job.json/.J.json for farm ones --
    for char, job_suffix in FARM:
        _write_json(os.path.join(cfg, "TestServer_%s.N.json" % char),
                    {"Profile": "N", "Character": char})
        _write_json(os.path.join(cfg, "TestServer_%s.%s.json" % (char, job_suffix)),
                    {"Profile": job_suffix, "Character": char})
    for char in STALL:
        _write_json(os.path.join(cfg, "TestServer_%s.N.json" % char),
                    {"Profile": "N", "Character": char})

    # --- decoys that must not enter the roster ------------------------------
    _write_json(os.path.join(cfg, "TestServer_Alpha.AutoStyria.json"), {"Profile": "AutoStyria"})
    _write_json(os.path.join(cfg, "TestServer_Alpha.Exit.json"), {"Profile": "Exit"})
    _write(os.path.join(cfg, "TestServer_Alpha.N.json.bak"), "{}")
    _write_json(os.path.join(cfg, "TestServer_odd.name.N.json"), {"Profile": "N"})
    _write_json(os.path.join(cfg, "TestServer_.N.json"), {"Profile": "N"})
    _write_json(os.path.join(cfg, "OtherServer_N.json"), {"Profile": "N"})

    # --- fleet status: the current switch to Job ----------------------------
    _write_json(os.path.join(fleet_dir, "Alpha.json"),
                _fleet("Alpha", "switch", NEW_CMD, "Job", "done", "DONE", "", now - 20))
    _write_json(os.path.join(fleet_dir, "Hotel.json"),
                _fleet("Hotel", "switch", NEW_CMD, "Job", "in_progress",
                       "STEP_4_LOAD_PROFILE", "Loading Job profile", now - 12))
    _write_json(os.path.join(fleet_dir, "Delta.json"),
                _fleet("Delta", "switch", NEW_CMD, "Job", "failed", "ABORTED",
                       "Bag full - cannot continue", now - 30))
    _write_json(os.path.join(fleet_dir, "Foxtrot.json"),
                _fleet("Foxtrot", "switch", NEW_CMD, "Job", "skipped", "InStyria", "", now - 45))
    _write_json(os.path.join(fleet_dir, "Echo.json"),
                _fleet("Echo", "switch", NEW_CMD, "Job", "skipped", "Stall", "", now - 50))
    _write_json(os.path.join(fleet_dir, "Golf.json"),
                _fleet("Golf", "switch", NEW_CMD, "Job", "done", "AlreadyActive", "", now - 40))
    # stale: this bot reported 25 minutes ago and never came back
    _write_json(os.path.join(fleet_dir, "Charlie.json"),
                _fleet("Charlie", "switch", NEW_CMD, "Job", "in_progress",
                       "STEP_2_RETURN_TOWN", "Using Return Scroll", now - 1500))
    # unreadable: caught mid-write / corrupt
    _write(os.path.join(fleet_dir, "India.json"), '{"char": "India", "op": "switch", ')
    # archived: this bot was offline for the current broadcast, so its file
    # still carries the previous command
    _write_json(os.path.join(fleet_dir, "Bravo.json"),
                _fleet("Bravo", "switch", OLD_CMD, "N", "done", "DONE", "", now - 5000))

    # --- lamp status --------------------------------------------------------
    _write_json(os.path.join(lamp_dir, "Alpha.json"),
                _lamp("Alpha", "alpha", 126, "DONE", "FARMING", "Script 126.txt", today, now - 60))
    _write_json(os.path.join(lamp_dir, "Hotel.json"),
                _lamp("Hotel", "hotel", 118, "WAITING_ACCEPT", "FARMING", "111-2.txt", today, now - 30))
    _write_json(os.path.join(lamp_dir, "Golf.json"),
                _lamp("Golf", "alpha", 111, "FARMING", "FARMING", "111-1.txt", today, now - 20))
    _write_json(os.path.join(lamp_dir, "Delta.json"),
                _lamp("Delta", "delta", 120, "WAITING_ACCEPT", "IDLE", "", today, now - 400))
    # stale lamp row: written yesterday, so the plugin would ignore it
    _write_json(os.path.join(lamp_dir, "Charlie.json"),
                _lamp("Charlie", "charlie", 115, "DONE", "IDLE", "", yesterday, now - 90000))
    _write_json(os.path.join(lamp_dir, "India.json"),
                _lamp("India", "india", 0, "WAITING_ACCEPT", "IDLE", "", today, now - 10))

    # --- broadcast commands -------------------------------------------------
    _write_json(os.path.join(cfg, "AutoStyria_SwitchCommand.json"), {
        "command_id": NEW_CMD, "target": "Job", "issued_at": round(now - 75, 3),
        "initiator": "Alpha", "schedule_key": "",
    })
    _write_json(os.path.join(cfg, "AutoStyria_ReloadCommand.json"), {
        "command_id": RELOAD_CMD, "issued_at": round(now - 9000, 3), "initiator": "Hotel",
    })

    # --- global settings ----------------------------------------------------
    _write(os.path.join(cfg, "AutoParty_ScheduleMode.txt"), "summer\n")
    _write(os.path.join(cfg, "AutoStyria_MainProfile.txt"), "Job\n")
    _write_json(os.path.join(cfg, "AutoStyria_LampConfig.json"), {
        "enabled": True, "start_hm": "18:00", "end_hm": "19:00",
        "hard_cutoff_hm": "21:30", "script_126": "Script 126.txt",
        "scripts_111": ["111-1.txt", "111-2.txt", "111-3.txt", "111-4.txt"],
        "radius": 35, "updated_at": round(now - 7200, 3),
    })

    # --- per-character settings under AutoStyria/ ---------------------------
    def settings(char: str, **over) -> None:
        payload = {
            "DisablePlugin": False,
            "IgnoreJobItemEquipmen": False,
            "DisconectAfterStyria": False,
            "AllowAutoRegister": True,
            "AutoClaimRewards": True,
            "ReturnToJobAfterStyria": False,
            "RegisterAt": "00:00",
            "styria days": {
                "Monday": False, "Tuesday": False, "Wednesday": False, "Thursday": False,
                "Friday": True, "Saturday": True, "Sunday": False,
            },
        }
        payload.update(over)
        _write_json(os.path.join(styria_dir, "AutoStyria_TestServer_%s.json" % char), payload)

    settings("Alpha")
    settings("Hotel", DisablePlugin=True)
    settings("Delta", AllowAutoRegister=False)
    settings("Foxtrot", DisconectAfterStyria=True, ReturnToJobAfterStyria=True)

    return cfg


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Write the fixture Config tree.")
    parser.add_argument("root")
    parser.add_argument("--now", type=float, default=None)
    args = parser.parse_args()
    print(build_fixture_dir(args.root, now=args.now))
