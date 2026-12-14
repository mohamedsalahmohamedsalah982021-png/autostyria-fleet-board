"""Read-only access to a phBot Config directory.

Nothing in this module opens a file for writing. Every read mirrors how the
plugin itself reads: ``utf-8-sig`` (the plugin writes with that BOM tolerance)
and, for JSON, a few quick retries because the plugin publishes files with an
atomic replace and a reader can catch the gap.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from . import constants as C

READ_ATTEMPTS = 3
READ_RETRY_SLEEP = 0.015  # ProfileSwitchEngine._read_cmd_file_safe (L3879-3890)


# --------------------------------------------------------------------------- #
# low level readers
# --------------------------------------------------------------------------- #
def _clip(text: str) -> str:
    text = " ".join(str(text).split())
    if len(text) > C.MAX_ERROR_CHARS:
        return text[: C.MAX_ERROR_CHARS] + "..."
    return text


def read_json_dict(path: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Return (dict, None) or (None, reason). Opens the file read-only."""
    if not os.path.isfile(path):
        return None, "missing"
    reason = "unreadable"
    for attempt in range(READ_ATTEMPTS):
        try:
            with open(path, "r", encoding="utf-8-sig") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return data, None
            reason = "not a JSON object"
        except Exception as exc:  # malformed or mid-replace
            reason = _clip("%s: %s" % (type(exc).__name__, exc))
        if attempt + 1 < READ_ATTEMPTS:
            time.sleep(READ_RETRY_SLEEP)
    return None, reason


def read_text(path: str) -> Tuple[Optional[str], Optional[str]]:
    if not os.path.isfile(path):
        return None, "missing"
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            return (fh.read() or ""), None
    except Exception as exc:
        return None, _clip("%s: %s" % (type(exc).__name__, exc))


# --------------------------------------------------------------------------- #
# what the board read, for the page footer
# --------------------------------------------------------------------------- #
@dataclass
class SourceRef:
    rel: str
    size: int
    mtime: float
    ok: bool
    note: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "path": self.rel,
            "bytes": self.size,
            "mtime": self.mtime,
            "ok": self.ok,
            "note": self.note,
        }


def _ref(path: str, rel: str, ok: bool, note: str = "") -> SourceRef:
    try:
        st = os.stat(path)
        return SourceRef(rel, st.st_size, st.st_mtime, ok, note)
    except OSError:
        return SourceRef(rel, 0, 0.0, ok, note)


# --------------------------------------------------------------------------- #
# roster
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class RosterEntry:
    """One account: a <Server>_<Char>.N.json profile in the Config directory."""

    server: str
    char: str
    job_profile: Optional[str] = None  # "Job" or "J" when a farm profile exists

    @property
    def is_farm(self) -> bool:
        return self.job_profile is not None

    def as_dict(self) -> Dict[str, Any]:
        return {
            "server": self.server,
            "char": self.char,
            "job_profile": self.job_profile,
            "is_farm": self.is_farm,
        }


def discover_roster(config_dir: str) -> Tuple[List[RosterEntry], List[str]]:
    """Mirror FleetStatusTracker._refresh_expected_bot_counts (L3638-3657).

    A file counts only when it ends with ``.N.json``, contains ``_``, and the
    character part has no dot. That dot rule is what keeps ``<char>.AutoStyria.json``
    and ``<char>.Exit.json`` out of the roster.
    """
    entries: List[RosterEntry] = []
    ignored: List[str] = []
    try:
        names = sorted(os.listdir(config_dir))
    except OSError as exc:
        return [], [_clip("cannot list config dir: %s" % exc)]

    for fn in names:
        if not fn.endswith(C.ROSTER_SUFFIX):
            continue
        if "_" not in fn:
            ignored.append(fn)
            continue
        server, rest = fn.split("_", 1)
        char = rest[: -len(C.ROSTER_SUFFIX)]
        if not char or "." in char:
            ignored.append(fn)
            continue
        job = None
        for suffix, tag in ((".Job.json", "Job"), (".J.json", "J")):
            if os.path.isfile(os.path.join(config_dir, "%s_%s%s" % (server, char, suffix))):
                job = tag
                break
        entries.append(RosterEntry(server=server, char=char, job_profile=job))

    entries.sort(key=lambda e: (e.char.lower(), e.server.lower()))
    return entries, ignored


# --------------------------------------------------------------------------- #
# one JSON file out of a status directory
# --------------------------------------------------------------------------- #
@dataclass
class JsonFile:
    name: str
    path: str
    data: Optional[Dict[str, Any]]
    error: Optional[str]
    size: int = 0
    mtime: float = 0.0


def read_status_dir(dir_path: str) -> Tuple[List[JsonFile], Optional[str]]:
    """Read every ``*.json`` in a status directory. Missing dir is not an error."""
    out: List[JsonFile] = []
    if not os.path.isdir(dir_path):
        return out, None
    try:
        names = sorted(os.listdir(dir_path))
    except OSError as exc:
        return out, _clip("cannot list %s: %s" % (dir_path, exc))
    for fn in names:
        if not fn.endswith(".json"):
            continue
        path = os.path.join(dir_path, fn)
        data, err = read_json_dict(path)
        ref = _ref(path, fn, err is None, err or "")
        out.append(
            JsonFile(name=fn, path=path, data=data, error=err, size=ref.size, mtime=ref.mtime)
        )
    return out, None
