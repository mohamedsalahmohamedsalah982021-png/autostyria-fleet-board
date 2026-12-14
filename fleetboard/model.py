"""Typed records for the four file shapes the plugin writes, plus board rows.

Field names are exactly the JSON keys the plugin writes. Where a key is odd
(``IgnoreJobItemEquipmen`` is missing its final "t"), the odd spelling is kept
because that is what is on disk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from . import constants as C


def _as_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value)


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


# --------------------------------------------------------------------------- #
# AutoStyria_FleetStatus/<char>.json          (FleetStatusTracker.report, L3666-3696)
# --------------------------------------------------------------------------- #
@dataclass
class FleetRecord:
    """One bot's own progress line.

    payload = {char, op, cmd_id, target, status, step, detail, ts}
    """

    char: str
    op: str
    cmd_id: int
    target: str
    status: str
    step: str
    detail: str
    ts: float
    source_file: str = ""

    @property
    def step_label(self) -> str:
        """The plugin's own short label for a step (L3616-3624)."""
        if self.step in C.STEP_SHORT_LABELS:
            return C.STEP_SHORT_LABELS[self.step]
        return self.step

    @property
    def is_terminal(self) -> bool:
        return self.status in ("done", "failed", "skipped")

    def as_dict(self) -> Dict[str, Any]:
        return {
            "char": self.char,
            "op": self.op,
            "cmd_id": self.cmd_id,
            "target": self.target,
            "status": self.status,
            "step": self.step,
            "detail": self.detail,
            "ts": self.ts,
            "source_file": self.source_file,
        }


def parse_fleet_record(data: Dict[str, Any], source_file: str = "") -> FleetRecord:
    return FleetRecord(
        char=_as_str(data.get("char")),
        op=_as_str(data.get("op")),
        cmd_id=_as_int(data.get("cmd_id")),
        target=_as_str(data.get("target")),
        status=_as_str(data.get("status")),
        step=_as_str(data.get("step")),
        detail=_as_str(data.get("detail")),
        ts=_as_float(data.get("ts")),
        source_file=source_file,
    )


# --------------------------------------------------------------------------- #
# AutoStyria_LampStatus/<char>.json           (GenieLampEngine._publish_status, L5281-5311)
# --------------------------------------------------------------------------- #
@dataclass
class LampRecord:
    """payload = {char, party_key, level, quest_state, state, script, date, ts}"""

    char: str
    party_key: str
    level: int
    quest_state: str
    state: str
    script: str
    date: str
    ts: float
    source_file: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "char": self.char,
            "party_key": self.party_key,
            "level": self.level,
            "quest_state": self.quest_state,
            "state": self.state,
            "script": self.script,
            "date": self.date,
            "ts": self.ts,
            "source_file": self.source_file,
        }


def parse_lamp_record(data: Dict[str, Any], source_file: str = "") -> LampRecord:
    return LampRecord(
        char=_as_str(data.get("char")),
        party_key=_as_str(data.get("party_key")),
        level=_as_int(data.get("level")),
        quest_state=_as_str(data.get("quest_state")),
        state=_as_str(data.get("state")),
        script=_as_str(data.get("script")),
        date=_as_str(data.get("date")),
        ts=_as_float(data.get("ts")),
        source_file=source_file,
    )


# --------------------------------------------------------------------------- #
# AutoStyria_SwitchCommand.json / AutoStyria_ReloadCommand.json
# --------------------------------------------------------------------------- #
@dataclass
class Command:
    """A fleet-wide broadcast command file.

    switch payload = {command_id, target, issued_at, initiator, schedule_key}   (L3932-3938)
    reload payload = {command_id, issued_at, initiator}                        (L4404-4408)
    """

    kind: str                      # "switch" | "reload"
    cmd_id: int
    issued_at: float
    target: str = ""               # switch only
    initiator: str = ""
    schedule_key: str = ""         # switch only; non-empty means it came from the schedule
    present: bool = False
    source_file: str = ""

    def age(self, now: float) -> Optional[float]:
        if not self.present or self.issued_at <= 0:
            return None
        return now - self.issued_at

    def within_window(self, now: float) -> Optional[bool]:
        """The plugin ignores a broadcast older than SWITCH_COMMAND_MAX_AGE_SEC (L4117)."""
        age = self.age(now)
        if age is None:
            return None
        return age <= C.SWITCH_COMMAND_MAX_AGE_SEC

    def as_dict(self, now: Optional[float] = None) -> Dict[str, Any]:
        out = {
            "kind": self.kind,
            "cmd_id": self.cmd_id,
            "issued_at": self.issued_at,
            "target": self.target,
            "initiator": self.initiator,
            "schedule_key": self.schedule_key,
            "present": self.present,
            "source_file": self.source_file,
        }
        if now is not None:
            out["age_sec"] = self.age(now)
            out["within_window"] = self.within_window(now)
        return out


def parse_command(kind: str, data: Optional[Dict[str, Any]], source_file: str = "") -> Command:
    if not isinstance(data, dict):
        return Command(kind=kind, cmd_id=0, issued_at=0.0, present=False, source_file=source_file)
    return Command(
        kind=kind,
        cmd_id=_as_int(data.get("command_id")),
        issued_at=_as_float(data.get("issued_at")),
        target=_as_str(data.get("target")),
        initiator=_as_str(data.get("initiator")),
        schedule_key=_as_str(data.get("schedule_key")),
        present=True,
        source_file=source_file,
    )


# --------------------------------------------------------------------------- #
# AutoStyria/AutoStyria_<Server>_<Char>.json  (SaveStyriaConfigIfJoined, L4886-4910)
# --------------------------------------------------------------------------- #
@dataclass
class StyriaSettings:
    disable_plugin: bool = False
    ignore_job_item_equip: bool = False   # on disk: "IgnoreJobItemEquipmen"
    disconnect_after_styria: bool = False
    allow_auto_register: bool = True
    auto_claim_rewards: bool = True
    return_to_job_after_styria: bool = False
    register_at: str = ""
    days: Dict[str, bool] = field(default_factory=dict)
    source_file: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "disable_plugin": self.disable_plugin,
            "ignore_job_item_equip": self.ignore_job_item_equip,
            "disconnect_after_styria": self.disconnect_after_styria,
            "allow_auto_register": self.allow_auto_register,
            "auto_claim_rewards": self.auto_claim_rewards,
            "return_to_job_after_styria": self.return_to_job_after_styria,
            "register_at": self.register_at,
            "days": dict(self.days),
            "source_file": self.source_file,
        }


def parse_styria_settings(data: Dict[str, Any], source_file: str = "") -> StyriaSettings:
    days_raw = data.get("styria days")
    days: Dict[str, bool] = {}
    if isinstance(days_raw, dict):
        for key in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"):
            days[key] = bool(days_raw.get(key, False))
    return StyriaSettings(
        disable_plugin=bool(data.get("DisablePlugin", False)),
        ignore_job_item_equip=bool(data.get("IgnoreJobItemEquipmen", False)),
        disconnect_after_styria=bool(data.get("DisconectAfterStyria", False)),
        allow_auto_register=bool(data.get("AllowAutoRegister", True)),
        auto_claim_rewards=bool(data.get("AutoClaimRewards", True)),
        return_to_job_after_styria=bool(data.get("ReturnToJobAfterStyria", False)),
        register_at=_as_str(data.get("RegisterAt")),
        days=days,
        source_file=source_file,
    )


# --------------------------------------------------------------------------- #
# AutoStyria_JobSchedule.json   (AutoJobScheduleEngine._write_state_to_disk, L4555-4570)
# --------------------------------------------------------------------------- #
@dataclass
class JobSchedule:
    """payload = {enabled, job_start_hm, return_n_hm, last_fired_key,
                  manual_override_key, updated_at}"""

    enabled: bool = False
    job_start_hm: str = ""
    return_n_hm: str = ""
    last_fired_key: str = ""
    manual_override_key: str = ""
    present: bool = False

    def as_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self.enabled,
            "job_start_hm": self.job_start_hm,
            "return_n_hm": self.return_n_hm,
            "last_fired_key": self.last_fired_key,
            "manual_override_key": self.manual_override_key,
            "present": self.present,
        }


def parse_job_schedule(data: Optional[Dict[str, Any]]) -> JobSchedule:
    if not isinstance(data, dict):
        return JobSchedule()
    return JobSchedule(
        enabled=bool(data.get("enabled", False)),
        job_start_hm=_as_str(data.get("job_start_hm")),
        return_n_hm=_as_str(data.get("return_n_hm")),
        last_fired_key=_as_str(data.get("last_fired_key")),
        manual_override_key=_as_str(data.get("manual_override_key")),
        present=True,
    )


# --------------------------------------------------------------------------- #
# board rows
# --------------------------------------------------------------------------- #
@dataclass
class CharRow:
    server: str
    char: str
    role: str                       # "Farm" | "Stall"
    in_roster: bool = True
    fleet: Optional[FleetRecord] = None
    lamp: Optional[LampRecord] = None
    settings: Optional[StyriaSettings] = None
    unreadable: List[str] = field(default_factory=list)

    # derived, filled by build.py
    state: str = "idle"             # done | working | failed | skipped | idle | unknown
    state_label: str = "No report"
    operation: str = ""
    target: str = ""
    step_label: str = ""
    detail: str = ""
    changed_at: Optional[float] = None
    age_sec: Optional[float] = None
    fresh: Optional[bool] = None    # within FLEET_STATUS_ACTIVE_WINDOW_SEC
    lamp_fresh: Optional[bool] = None
    flags: List[str] = field(default_factory=list)
    severity: int = 0

    @property
    def level(self) -> Optional[int]:
        if self.lamp and self.lamp.level > 0:
            return self.lamp.level
        return None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "server": self.server,
            "char": self.char,
            "role": self.role,
            "in_roster": self.in_roster,
            "state": self.state,
            "state_label": self.state_label,
            "operation": self.operation,
            "target": self.target,
            "step": self.step_label,
            "detail": self.detail,
            "changed_at": self.changed_at,
            "age_sec": self.age_sec,
            "fresh": self.fresh,
            "lamp_fresh": self.lamp_fresh,
            "level": self.level,
            "flags": list(self.flags),
            "fleet": self.fleet.as_dict() if self.fleet else None,
            "lamp": self.lamp.as_dict() if self.lamp else None,
            "settings": self.settings.as_dict() if self.settings else None,
            "unreadable": list(self.unreadable),
        }


@dataclass
class CommandSummary:
    cmd_id: int
    op: str
    target: str
    done: int
    working: int
    failed: int
    skipped: int
    total: int
    denom_basis: str
    last_ts: float
    records: List[FleetRecord] = field(default_factory=list)
    failures: List[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return self.working == 0 and self.done >= self.total and self.failed == 0

    def as_dict(self) -> Dict[str, Any]:
        return {
            "cmd_id": self.cmd_id,
            "op": self.op,
            "target": self.target,
            "done": self.done,
            "working": self.working,
            "failed": self.failed,
            "skipped": self.skipped,
            "total": self.total,
            "complete": self.complete,
            "denom_basis": self.denom_basis,
            "last_ts": self.last_ts,
            "failures": list(self.failures),
        }


@dataclass
class Board:
    config_dir: str
    now: float
    roster: List[CharRow] = field(default_factory=list)
    summaries: List[CommandSummary] = field(default_factory=list)
    switch_command: Optional[Command] = None
    reload_command: Optional[Command] = None
    schedule_mode: str = ""
    main_profile: str = ""
    lamp_enabled: Optional[bool] = None
    lamp_window: str = ""
    job_schedule: Optional[JobSchedule] = None
    main_profile_from_file: bool = False
    schedule_mode_from_file: bool = False
    fleet_dir_present: bool = False
    lamp_dir_present: bool = False
    settings_dir_present: bool = False
    redacted: bool = False
    expected_total: int = 0
    expected_farm: int = 0
    sources: List[Any] = field(default_factory=list)
    problems: List[str] = field(default_factory=list)

    def counts(self) -> Dict[str, int]:
        out = {"total": len(self.roster), "farm": 0, "stall": 0,
               "done": 0, "working": 0, "failed": 0, "skipped": 0,
               "idle": 0, "unknown": 0, "stale": 0}
        for row in self.roster:
            if row.role == "Farm":
                out["farm"] += 1
            else:
                out["stall"] += 1
            if row.state in out:
                out[row.state] += 1
            if row.fresh is False:
                out["stale"] += 1
        return out
