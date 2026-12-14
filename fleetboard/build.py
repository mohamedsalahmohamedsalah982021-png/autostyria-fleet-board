"""Assemble a Board from a phBot Config directory. Read-only, no network."""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional, Tuple

from . import constants as C
from . import model as M
from . import sources as S


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _local_date(ts: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def _dominant(values: List[str], default: str = "") -> str:
    counts: Dict[str, int] = {}
    for value in values:
        if value:
            counts[value] = counts.get(value, 0) + 1
    if not counts:
        return default
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]


def _denominator(op: str, target: str, done: int, working: int, failed: int,
                 skipped: int, expected_total: int, expected_farm: int) -> Tuple[int, str]:
    """The plugin's own done/total maths.

    reload (L3818):  denom = max(total - skipped, done + failed, 1)
    switch (L3834):  expected = farm bots when target is Job, else total - skipped
                     denom    = max(expected, done + working + failed, 1)
    Note the switch-to-Job branch does not subtract skipped; that quirk is
    reproduced here on purpose so the board and the plugin label agree.
    """
    if op == "reload":
        base = expected_total - skipped
        floor = done + failed
        basis = "roster %d \u2212 %d skipped = %d" % (expected_total, skipped, base)
    elif target == "Job":
        base = expected_farm
        floor = done + working + failed
        basis = "%d farm characters" % expected_farm
    else:
        base = expected_total - skipped
        floor = done + working + failed
        basis = "roster %d \u2212 %d skipped = %d" % (expected_total, skipped, base)
    if floor > base:
        basis += ", raised to %d by the reports on file" % floor
    return max(base, floor, 1), basis


def _parse_schedule_mode(raw: Optional[str]) -> str:
    """_read_schedule_mode_override (L540-556)."""
    if raw is None:
        return ""
    value = raw.strip().lower()
    if "winter" in value:
        return C.SCHEDULE_MODE_WINTER
    if "summer" in value:
        return C.SCHEDULE_MODE_SUMMER
    if "auto" in value:
        return C.SCHEDULE_MODE_AUTO_DST
    return ""


def _parse_main_profile(raw: Optional[str]) -> str:
    """_read_main_profile_override (L592-607). Defaults to N when absent."""
    if raw is None:
        return C.MAIN_PROFILE_N
    value = raw.strip().lower()
    if value == "n":
        return C.MAIN_PROFILE_N
    if value in ("job", "j"):
        return C.MAIN_PROFILE_JOB
    return C.MAIN_PROFILE_N


def _dir_ref(path: str, rel: str, file_count: int) -> S.SourceRef:
    """A directory in the provenance list: a file count, not an inode size."""
    if not os.path.isdir(path):
        return S.SourceRef(rel, 0, 0.0, False, "missing")
    try:
        mtime = os.stat(path).st_mtime
    except OSError:
        mtime = 0.0
    return S.SourceRef(rel, 0, mtime, True, "%d file(s)" % file_count)


def _settings_path(config_dir: str, server: str, char: str) -> str:
    """getStyriaPath() + getStyriaConfig() (L4830-4841)."""
    return os.path.join(
        config_dir, C.STYRIA_SETTINGS_DIRNAME,
        "%s_%s_%s.json" % (C.STYRIA_SETTINGS_PREFIX, server, char),
    )


# --------------------------------------------------------------------------- #
# build
# --------------------------------------------------------------------------- #
def build_board(config_dir: str, now: Optional[float] = None) -> M.Board:
    now = time.time() if now is None else float(now)
    config_dir = os.path.abspath(config_dir)
    board = M.Board(config_dir=config_dir, now=now)

    if not os.path.isdir(config_dir):
        board.problems.append("Config directory does not exist: %s" % config_dir)
        return board

    sources: List[S.SourceRef] = []

    # 1. roster -------------------------------------------------------------
    roster, ignored = S.discover_roster(config_dir)
    board.expected_total = len(roster)
    farm = sum(1 for e in roster if e.is_farm)
    # FleetStatusTracker._refresh_expected_bot_counts (L3651): farm falls back to total
    board.expected_farm = farm if farm > 0 else len(roster)
    if not roster:
        board.problems.append("No <Server>_<Char>.N.json profiles found in %s" % config_dir)
    if ignored:
        board.problems.append(
            "%d file(s) ending in .N.json ignored by the roster rule: %s"
            % (len(ignored), ", ".join(ignored[:5]))
        )

    # 2. fleet status records ----------------------------------------------
    fleet_dir = os.path.join(config_dir, C.FLEET_STATUS_DIRNAME)
    board.fleet_dir_present = os.path.isdir(fleet_dir)
    fleet_files, fleet_dir_err = S.read_status_dir(fleet_dir)
    if fleet_dir_err:
        board.problems.append(fleet_dir_err)
    fleet_by_char: Dict[str, M.FleetRecord] = {}
    fleet_errors: Dict[str, str] = {}
    for jf in fleet_files:
        if jf.data is None:
            fleet_errors[jf.name] = jf.error or "unreadable"
            continue
        rec = M.parse_fleet_record(jf.data, jf.name)
        if not rec.char:
            rec.char = jf.name[: -len(".json")]
        key = rec.char.lower()
        # One file per character; if duplicates ever appear keep the newest.
        if key not in fleet_by_char or rec.ts >= fleet_by_char[key].ts:
            fleet_by_char[key] = rec
    sources.append(_dir_ref(fleet_dir, C.FLEET_STATUS_DIRNAME + "/", len(fleet_files)))

    # 3. lamp status records -----------------------------------------------
    lamp_dir = os.path.join(config_dir, C.LAMP_STATUS_DIRNAME)
    board.lamp_dir_present = os.path.isdir(lamp_dir)
    lamp_files, lamp_dir_err = S.read_status_dir(lamp_dir)
    if lamp_dir_err:
        board.problems.append(lamp_dir_err)
    lamp_by_char: Dict[str, M.LampRecord] = {}
    for jf in lamp_files:
        if jf.data is None:
            continue
        rec = M.parse_lamp_record(jf.data, jf.name)
        if not rec.char:
            rec.char = jf.name[: -len(".json")]
        key = rec.char.lower()
        if key not in lamp_by_char or rec.ts >= lamp_by_char[key].ts:
            lamp_by_char[key] = rec
    sources.append(_dir_ref(lamp_dir, C.LAMP_STATUS_DIRNAME + "/", len(lamp_files)))

    # 4. command files ------------------------------------------------------
    switch_path = os.path.join(config_dir, C.SWITCH_COMMAND_FILENAME)
    switch_data, switch_err = S.read_json_dict(switch_path)
    board.switch_command = M.parse_command("switch", switch_data, C.SWITCH_COMMAND_FILENAME)
    sources.append(S._ref(switch_path, C.SWITCH_COMMAND_FILENAME, switch_data is not None,
                          switch_err or ""))

    reload_path = os.path.join(config_dir, C.RELOAD_COMMAND_FILENAME)
    reload_data, reload_err = S.read_json_dict(reload_path)
    board.reload_command = M.parse_command("reload", reload_data, C.RELOAD_COMMAND_FILENAME)
    sources.append(S._ref(reload_path, C.RELOAD_COMMAND_FILENAME, reload_data is not None,
                          reload_err or ""))

    # 5. schedule mode / main profile / lamp config -------------------------
    mode_raw, mode_err = S.read_text(os.path.join(config_dir, C.SCHEDULE_MODE_FILENAME))
    board.schedule_mode = _parse_schedule_mode(mode_raw)
    board.schedule_mode_from_file = mode_raw is not None
    sources.append(S._ref(os.path.join(config_dir, C.SCHEDULE_MODE_FILENAME),
                          C.SCHEDULE_MODE_FILENAME, mode_raw is not None, mode_err or ""))

    profile_raw, profile_err = S.read_text(os.path.join(config_dir, C.MAIN_PROFILE_FILENAME))
    board.main_profile = _parse_main_profile(profile_raw)
    board.main_profile_from_file = profile_raw is not None
    sources.append(S._ref(os.path.join(config_dir, C.MAIN_PROFILE_FILENAME),
                          C.MAIN_PROFILE_FILENAME, profile_raw is not None, profile_err or ""))

    lamp_cfg_path = os.path.join(config_dir, C.LAMP_CONFIG_FILENAME)
    lamp_cfg, lamp_cfg_err = S.read_json_dict(lamp_cfg_path)
    if lamp_cfg:
        board.lamp_enabled = bool(lamp_cfg.get("enabled", True))
        start = str(lamp_cfg.get("start_hm") or "")
        end = str(lamp_cfg.get("end_hm") or "")
        board.lamp_window = "%s-%s" % (start, end) if start and end else ""
    sources.append(S._ref(lamp_cfg_path, C.LAMP_CONFIG_FILENAME, lamp_cfg is not None,
                          lamp_cfg_err or ""))

    sched_path = os.path.join(config_dir, C.JOB_SCHEDULE_FILENAME)
    sched_data, sched_err = S.read_json_dict(sched_path)
    board.job_schedule = M.parse_job_schedule(sched_data)
    sources.append(S._ref(sched_path, C.JOB_SCHEDULE_FILENAME, sched_data is not None,
                          sched_err or ""))

    # 6. per-character settings --------------------------------------------
    settings_dir = os.path.join(config_dir, C.STYRIA_SETTINGS_DIRNAME)
    board.settings_dir_present = os.path.isdir(settings_dir)
    settings_count = 0
    if os.path.isdir(settings_dir):
        try:
            settings_count = len([f for f in os.listdir(settings_dir) if f.endswith(".json")])
        except OSError:
            settings_count = 0
    sources.append(_dir_ref(settings_dir, C.STYRIA_SETTINGS_DIRNAME + "/", settings_count))

    # 7. rows: roster first, then any status record with no roster profile --
    today = _local_date(now)
    rows: List[M.CharRow] = []
    for entry in roster:
        row = M.CharRow(
            server=entry.server,
            char=entry.char,
            role="Farm" if entry.is_farm else "Stall",
            in_roster=True,
        )
        row.fleet = fleet_by_char.get(entry.char.lower())
        row.lamp = lamp_by_char.get(entry.char.lower())
        sdata, serr = S.read_json_dict(_settings_path(config_dir, entry.server, entry.char))
        if sdata is not None:
            row.settings = M.parse_styria_settings(sdata)
        elif serr and serr != "missing":
            row.unreadable.append("settings: %s" % serr)
        rows.append(row)

    roster_keys = {e.char.lower() for e in roster}
    for key, rec in fleet_by_char.items():
        if key in roster_keys:
            continue
        row = M.CharRow(server="", char=rec.char, role="?", in_roster=False)
        row.fleet = rec
        row.lamp = lamp_by_char.get(key)
        rows.append(row)

    # 8. derive each row ----------------------------------------------------
    live = [c for c in (board.switch_command, board.reload_command) if c and c.present]
    live_cmd_id = max(live, key=lambda c: (c.issued_at, c.cmd_id)).cmd_id if live else 0
    for row in rows:
        _derive_row(row, now, today, fleet_errors, live_cmd_id,
                    board.settings_dir_present)

    rows.sort(key=lambda r: (r.severity, r.fresh is False, r.char.lower(), r.server.lower()))
    board.roster = rows

    # 9. one summary per cmd_id --------------------------------------------
    by_cmd: Dict[int, List[M.FleetRecord]] = {}
    for rec in fleet_by_char.values():
        if rec.cmd_id <= 0:
            continue
        by_cmd.setdefault(rec.cmd_id, []).append(rec)

    summaries: List[M.CommandSummary] = []
    for cmd_id, recs in by_cmd.items():
        done = sum(1 for r in recs if r.status == "done")
        working = sum(1 for r in recs if r.status == "in_progress")
        failed = sum(1 for r in recs if r.status == "failed")
        skipped = sum(1 for r in recs if r.status == "skipped")
        op = _dominant([r.op for r in recs], "switch")
        target = _dominant([r.target for r in recs], "")
        total, basis = _denominator(op, target, done, working, failed, skipped,
                                    board.expected_total, board.expected_farm)
        failures = [
            "%s (%s)" % (r.char, _short_failure(r)) for r in sorted(recs, key=lambda x: x.char.lower())
            if r.status == "failed"
        ]
        summaries.append(M.CommandSummary(
            cmd_id=cmd_id, op=op, target=target, done=done, working=working,
            failed=failed, skipped=skipped, total=total, denom_basis=basis,
            last_ts=max(r.ts for r in recs), records=recs, failures=failures,
        ))
    summaries.sort(key=lambda s: s.last_ts, reverse=True)
    board.summaries = summaries

    board.sources = sources
    return board


def _short_failure(rec: M.FleetRecord) -> str:
    """The plugin's own shortening of a failure detail (L3787-3798)."""
    det = (rec.detail or "").lower()
    if "full" in det:
        return "Full Bag"
    if "scroll" in det or "town" in det:
        return "No Town/Scroll"
    if "suit" in det:
        return "Suit Error"
    if "party" in det:
        return "Party Stuck"
    return (rec.detail[:18] if rec.detail else "Error")


def _derive_row(row: M.CharRow, now: float, today: str,
                fleet_errors: Dict[str, str], live_cmd_id: int = 0,
                settings_dir_present: bool = True) -> None:
    rec = row.fleet
    clock_skew = False
    if rec is None:
        err = fleet_errors.get("%s.json" % row.char)
        if err:
            row.state = "unknown"
            row.state_label = "Unreadable record"
            row.unreadable.append("fleet status: %s" % err)
        else:
            row.state = "idle"
            row.state_label = "No report"
        row.severity = 5 if row.state == "idle" else 1
    else:
        row.operation = {"switch": "Switch", "reload": "Reload"}.get(rec.op, rec.op or "\u2014")
        row.target = rec.target or "\u2014"
        row.step_label = rec.step_label
        row.detail = rec.detail
        row.changed_at = rec.ts
        delta = now - rec.ts
        row.age_sec = max(0.0, delta) if rec.ts > 0 else None
        if rec.ts <= 0:
            row.fresh = False
        elif delta < -C.FUTURE_SKEW_TOLERANCE_SEC:
            # the record claims a time ahead of this machine's clock
            row.fresh = False
            clock_skew = True
        else:
            row.fresh = delta <= C.FLEET_STATUS_ACTIVE_WINDOW_SEC

        if rec.status == "done":
            row.state = "done"
            row.state_label = "Done" if rec.step != C.STEP_ALREADY_ACTIVE else "Done (already active)"
            row.severity = 4
        elif rec.status == "in_progress":
            row.state = "working"
            row.state_label = "Working"
            row.severity = 2
        elif rec.status == "failed":
            row.state = "failed"
            row.state_label = "Failed"
            row.severity = 0
        elif rec.status == "skipped":
            row.state = "skipped"
            row.state_label = {
                C.STEP_IN_STYRIA: "Skipped (in Styria)",
                C.STEP_STALL: "Skipped (stall)",
                C.STEP_BUSY: "Skipped (busy)",
            }.get(rec.step, "Skipped")
            row.severity = 3
        else:
            row.state = "unknown"
            row.state_label = "Unknown status"
            row.severity = 1

    lamp = row.lamp
    if lamp is not None:
        ahead = (now - lamp.ts) < -C.FUTURE_SKEW_TOLERANCE_SEC
        row.lamp_fresh = (not ahead) and (lamp.date == today) and (
            (now - lamp.ts) <= C.LAMP_STATUS_FRESH_SEC)

    flags: List[str] = []
    if clock_skew:
        flags.append("Clock mismatch")
    if rec is not None and live_cmd_id and rec.cmd_id and rec.cmd_id != live_cmd_id:
        flags.append("Earlier command")
    if not row.in_roster:
        flags.append("No .N.json profile")
    st = row.settings
    if st is not None:
        if st.disable_plugin:
            flags.append("Plugin off")
        if not st.allow_auto_register:
            flags.append("Auto-register off")
        if st.disconnect_after_styria:
            flags.append("Disconnect after")
        if st.return_to_job_after_styria:
            flags.append("Returns to Job")
    elif row.in_roster and settings_dir_present:
        flags.append("No settings file")
    row.flags = flags


# --------------------------------------------------------------------------- #
# redaction, for sharing a board without exposing account names
# --------------------------------------------------------------------------- #
def redact_board(board: M.Board) -> M.Board:
    """Replace every character and server name with a stable generic label.

    Numbers, timestamps, states and flags are untouched, so the page still
    describes the same fleet; only the identities change. Applied to the model,
    not to the HTML, so no name can survive in an attribute or a search string.
    """
    import re

    chars = sorted({row.char for row in board.roster if row.char}, key=lambda s: s.lower())
    char_map = {}
    for index, name in enumerate(chars, start=1):
        char_map.setdefault(name.lower(), "Char %02d" % index)
    servers = sorted({row.server for row in board.roster if row.server}, key=lambda s: s.lower())
    server_map = {}
    for index, name in enumerate(servers):
        server_map.setdefault(name.lower(), "Server %s" % chr(ord("A") + index))

    def ch(name: str) -> str:
        return char_map.get((name or "").lower(), "Char ??")

    def sv(name: str) -> str:
        return server_map.get((name or "").lower(), "Server ?")

    def scrub(text: str) -> str:
        """Free text that may quote a name, such as a filename in a note."""
        if not text:
            return text
        pairs = [(n, label) for n, label in char_map.items()] + [
            (n, label) for n, label in server_map.items()]
        for name, label in sorted(pairs, key=lambda p: -len(p[0])):
            text = re.sub(re.escape(name), label, text, flags=re.IGNORECASE)
        return text

    for row in board.roster:
        row.server = sv(row.server)
        row.char = ch(row.char)
        if row.fleet is not None:
            row.fleet.char = ch(row.fleet.char)
            row.fleet.source_file = scrub(row.fleet.source_file)
        if row.lamp is not None:
            row.lamp.char = ch(row.lamp.char)
            row.lamp.party_key = ch(row.lamp.party_key)
            row.lamp.source_file = scrub(row.lamp.source_file)
        if row.settings is not None:
            row.settings.source_file = scrub(row.settings.source_file)
        row.unreadable = [scrub(item) for item in row.unreadable]

    for summary in board.summaries:
        summary.failures = [scrub(item) for item in summary.failures]
        for rec in summary.records:
            rec.char = ch(rec.char)
            rec.source_file = scrub(rec.source_file)

    for command in (board.switch_command, board.reload_command):
        if command is not None and command.initiator:
            command.initiator = ch(command.initiator)

    board.problems = [scrub(item) for item in board.problems]
    board.redacted = True
    return board
