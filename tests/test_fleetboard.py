"""Tests for the read-only AutoStyria fleet board.

Run with:  python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fleetboard import cli, constants as C, model as M, render as R  # noqa: E402
from fleetboard.build import build_board, _denominator, _parse_main_profile  # noqa: E402
from fleetboard.build import _parse_schedule_mode  # noqa: E402
from tests.make_fixtures import (  # noqa: E402
    NEW_CMD, OLD_CMD, RELOAD_CMD, build_fixture_dir,
)

NOW = 1765600000.0  # fixed reference so ages and dates are stable


def _snapshot(root):
    """Every path, its bytes hash and its mtime, so a write cannot hide."""
    out = {}
    for base, _dirs, files in os.walk(root):
        for name in sorted(files):
            path = os.path.join(base, name)
            st = os.stat(path)
            with open(path, "rb") as fh:
                digest = hashlib.sha256(fh.read()).hexdigest()
            out[os.path.relpath(path, root)] = (st.st_size, st.st_mtime_ns, digest)
    return out


class FixtureCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="fleetboard-")
        cls.cfg = build_fixture_dir(cls.tmp, now=NOW)
        cls.board = build_board(cls.cfg, now=NOW)
        cls.rows = {row.char: row for row in cls.board.roster}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)


# --------------------------------------------------------------------------- #
class TestRoster(FixtureCase):
    def test_counts_match_the_profiles_on_disk(self):
        self.assertEqual(self.board.expected_total, 11)
        self.assertEqual(self.board.expected_farm, 9)

    def test_stall_is_a_character_without_a_job_profile(self):
        self.assertEqual(self.rows["Stall1"].role, "Stall")
        self.assertEqual(self.rows["Alpha"].role, "Farm")

    def test_j_profile_counts_as_a_farm_profile(self):
        self.assertEqual(self.rows["Hotel"].role, "Farm")
        self.assertEqual(self.rows["Hotel"].fleet is not None, True)

    def test_decoys_stay_out_of_the_roster(self):
        names = set(self.rows)
        for decoy in ("Alpha.AutoStyria", "Alpha.Exit", "odd.name", "", "OtherServer_N"):
            self.assertNotIn(decoy, names)
        self.assertNotIn("TestServer_Alpha.N.json.bak", names)

    def test_ignored_candidates_are_reported_not_hidden(self):
        joined = " ".join(self.board.problems)
        self.assertIn("TestServer_odd.name.N.json", joined)
        self.assertIn("TestServer_.N.json", joined)


class TestFleetRecords(FixtureCase):
    def test_done(self):
        row = self.rows["Alpha"]
        self.assertEqual((row.state, row.state_label), ("done", "Done"))
        self.assertEqual(row.operation, "Switch")
        self.assertEqual(row.target, "Job")
        self.assertTrue(row.fresh)

    def test_already_active_is_a_done_with_a_reason(self):
        row = self.rows["Golf"]
        self.assertEqual(row.state, "done")
        self.assertEqual(row.state_label, "Done (already active)")

    def test_failed_keeps_the_plugin_detail(self):
        row = self.rows["Delta"]
        self.assertEqual(row.state, "failed")
        self.assertEqual(row.detail, "Bag full - cannot continue")
        self.assertEqual(row.severity, 0)

    def test_skipped_in_styria(self):
        self.assertEqual(self.rows["Foxtrot"].state_label, "Skipped (in Styria)")

    def test_skipped_stall(self):
        self.assertEqual(self.rows["Echo"].state_label, "Skipped (stall)")

    def test_working_shows_the_plugin_step_label(self):
        row = self.rows["Hotel"]
        self.assertEqual(row.state, "working")
        self.assertEqual(row.step_label, "Profile")
        self.assertEqual(self.rows["Charlie"].step_label, "Town")

    def test_stale_uses_the_plugin_240_second_window(self):
        row = self.rows["Charlie"]
        self.assertFalse(row.fresh)
        self.assertAlmostEqual(row.age_sec, 1500.0, places=1)
        # a row inside the window stays fresh
        self.assertTrue(self.rows["Hotel"].fresh)
        self.assertLess(self.rows["Hotel"].age_sec, C.FLEET_STATUS_ACTIVE_WINDOW_SEC)

    def test_the_freshness_boundary_is_exactly_240_seconds(self):
        from fleetboard.build import _derive_row

        def age_at(age):
            row = M.CharRow(server="TestServer", char="B", role="Farm")
            row.fleet = M.parse_fleet_record({
                "char": "B", "op": "switch", "cmd_id": 9, "target": "Job",
                "status": "in_progress", "step": "STEP_1_STOP_BOT",
                "detail": "", "ts": NOW - age,
            })
            _derive_row(row, NOW, "2026-12-14", {})
            return row.fresh

        self.assertTrue(age_at(239.0))
        self.assertTrue(age_at(240.0))
        self.assertFalse(age_at(240.5))

    def test_unreadable_record_is_flagged_not_guessed(self):
        row = self.rows["India"]
        self.assertEqual(row.state, "unknown")
        self.assertEqual(row.state_label, "Unreadable record")
        self.assertTrue(row.unreadable)

    def test_archived_record_keeps_its_own_command(self):
        row = self.rows["Bravo"]
        self.assertEqual(row.fleet.cmd_id, OLD_CMD)
        self.assertEqual(row.fleet.target, "N")

    def test_missing_record_is_no_report(self):
        for char in ("Stall1", "Stall2"):
            self.assertEqual(self.rows[char].state, "idle")
            self.assertEqual(self.rows[char].state_label, "No report")
            self.assertIsNone(self.rows[char].changed_at)

    def test_rows_sort_problems_first(self):
        severities = [row.severity for row in self.board.roster]
        self.assertEqual(severities, sorted(severities))


class TestSummaries(FixtureCase):
    def test_one_summary_per_command(self):
        ids = [s.cmd_id for s in self.board.summaries]
        self.assertEqual(ids, [NEW_CMD, OLD_CMD])

    def test_current_command_counts(self):
        s = [x for x in self.board.summaries if x.cmd_id == NEW_CMD][0]
        self.assertEqual((s.op, s.target), ("switch", "Job"))
        self.assertEqual((s.done, s.working, s.failed, s.skipped), (2, 2, 1, 2))

    def test_switch_to_job_divides_by_farm_characters(self):
        s = [x for x in self.board.summaries if x.cmd_id == NEW_CMD][0]
        self.assertEqual(s.total, 9)
        self.assertIn("farm characters", s.denom_basis)

    def test_switch_to_n_divides_by_roster_minus_skipped(self):
        s = [x for x in self.board.summaries if x.cmd_id == OLD_CMD][0]
        self.assertEqual(s.total, 11)
        self.assertIn("roster", s.denom_basis)

    def test_failure_line_uses_the_plugin_shortening(self):
        s = [x for x in self.board.summaries if x.cmd_id == NEW_CMD][0]
        self.assertEqual(s.failures, ["Delta (Full Bag)"])

    def test_denominator_maths(self):
        self.assertEqual(_denominator("reload", "", 5, 0, 1, 2, 11, 9)[0], 9)
        self.assertEqual(_denominator("reload", "", 9, 0, 0, 2, 11, 9)[0], 9)
        self.assertEqual(_denominator("switch", "Job", 2, 2, 1, 2, 11, 9)[0], 9)
        self.assertEqual(_denominator("switch", "N", 2, 2, 1, 2, 11, 9)[0], 9)
        # the floor wins when more bots reported than the roster implies
        self.assertEqual(_denominator("switch", "Job", 8, 4, 0, 0, 3, 3)[0], 12)
        # never zero
        self.assertEqual(_denominator("reload", "", 0, 0, 0, 5, 5, 5)[0], 1)


class TestCommandsAndGlobals(FixtureCase):
    def test_switch_command_fields(self):
        cmd = self.board.switch_command
        self.assertTrue(cmd.present)
        self.assertEqual(cmd.cmd_id, NEW_CMD)
        self.assertEqual(cmd.target, "Job")
        self.assertEqual(cmd.initiator, "Alpha")
        self.assertAlmostEqual(cmd.age(NOW), 75.0, places=2)
        self.assertTrue(cmd.within_window(NOW))

    def test_reload_command_is_older_and_outside_the_window(self):
        cmd = self.board.reload_command
        self.assertTrue(cmd.present)
        self.assertEqual(cmd.cmd_id, RELOAD_CMD)
        self.assertFalse(cmd.within_window(NOW))

    def test_window_boundary(self):
        cmd = M.Command(kind="switch", cmd_id=1, issued_at=NOW - 180.0, present=True)
        self.assertTrue(cmd.within_window(NOW))
        cmd = M.Command(kind="switch", cmd_id=1, issued_at=NOW - 181.0, present=True)
        self.assertFalse(cmd.within_window(NOW))

    def test_missing_command_file_is_absent_not_an_error(self):
        empty = tempfile.mkdtemp(prefix="fleetboard-empty-")
        try:
            board = build_board(empty, now=NOW)
            self.assertFalse(board.switch_command.present)
            self.assertEqual(board.switch_command.cmd_id, 0)
            self.assertIsNone(board.switch_command.within_window(NOW))
        finally:
            shutil.rmtree(empty, ignore_errors=True)

    def test_schedule_mode_vocabulary(self):
        self.assertEqual(self.board.schedule_mode, "summer")
        self.assertEqual(_parse_schedule_mode("Winter\n"), "winter")
        self.assertEqual(_parse_schedule_mode("AUTO\n"), "auto_dst")
        self.assertEqual(_parse_schedule_mode("nonsense\n"), "")
        self.assertEqual(_parse_schedule_mode(None), "")

    def test_main_profile_vocabulary(self):
        self.assertEqual(self.board.main_profile, "Job")
        self.assertEqual(_parse_main_profile("n\n"), "N")
        self.assertEqual(_parse_main_profile("J"), "Job")
        self.assertEqual(_parse_main_profile(None), "N")
        self.assertEqual(_parse_main_profile("garbage"), "N")

    def test_lamp_window_from_config(self):
        self.assertTrue(self.board.lamp_enabled)
        self.assertEqual(self.board.lamp_window, "18:00-19:00")


class TestLamp(FixtureCase):
    def test_level_comes_from_the_lamp_record(self):
        self.assertEqual(self.rows["Alpha"].level, 126)
        self.assertEqual(self.rows["Hotel"].level, 118)

    def test_zero_level_is_shown_as_unknown(self):
        self.assertIsNone(self.rows["India"].level)

    def test_quest_state_and_script(self):
        lamp = self.rows["Alpha"].lamp
        self.assertEqual(lamp.quest_state, "DONE")
        self.assertEqual(lamp.state, "FARMING")
        self.assertEqual(lamp.script, "Script 126.txt")
        self.assertEqual(lamp.party_key, "alpha")

    def test_yesterdays_lamp_row_is_not_fresh(self):
        self.assertFalse(self.rows["Charlie"].lamp_fresh)
        self.assertTrue(self.rows["Alpha"].lamp_fresh)

    def test_no_lamp_record_leaves_fields_empty(self):
        self.assertIsNone(self.rows["Stall1"].lamp)
        self.assertIsNone(self.rows["Stall1"].level)


class TestSettings(FixtureCase):
    def test_settings_file_is_read_per_character(self):
        st = self.rows["Alpha"].settings
        self.assertIsNotNone(st)
        self.assertEqual(st.register_at, "00:00")
        self.assertTrue(st.days["Friday"])
        self.assertFalse(st.days["Monday"])

    def test_odd_key_spelling_is_read_as_written(self):
        # on disk the key is "IgnoreJobItemEquipmen" (no trailing t)
        path = os.path.join(self.cfg, "AutoStyria", "AutoStyria_TestServer_Alpha.json")
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
        self.assertIn("IgnoreJobItemEquipmen", raw)
        self.assertTrue(self.rows["Alpha"].settings is not None)

    def test_flags_surface_from_settings(self):
        self.assertIn("Plugin off", self.rows["Hotel"].flags)
        self.assertIn("Auto-register off", self.rows["Delta"].flags)
        self.assertIn("Returns to Job", self.rows["Foxtrot"].flags)

    def test_missing_settings_file_is_flagged(self):
        self.assertIn("No settings file", self.rows["Echo"].flags)


class TestRender(FixtureCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.html = R.render_html(cls.board)

    def test_page_is_self_contained(self):
        self.assertIn("<!DOCTYPE html>", self.html)
        self.assertNotIn("<script src", self.html)
        self.assertNotIn("<link ", self.html)
        self.assertNotIn("http://", self.html)
        self.assertNotIn("https://", self.html)

    def test_every_character_has_a_row(self):
        for row in self.board.roster:
            self.assertIn(">%s</td>" % row.char, self.html)

    def test_status_classes_are_present(self):
        for state in ("st-failed", "st-working", "st-skipped", "st-done", "st-idle"):
            self.assertIn(state, self.html)

    def test_stale_rows_are_marked(self):
        self.assertIn("stale", self.html)
        self.assertIn("class=\"r-working stale\"", self.html)

    def test_summary_cards_render_progress(self):
        self.assertIn("2</span><span class=\"of\">/ 9 done", self.html)
        self.assertIn("Archived", self.html)

    def test_failed_detail_is_shown(self):
        self.assertIn("Bag full - cannot continue", self.html)

    def test_page_states_the_windows_it_uses(self):
        self.assertIn("240", self.html)
        self.assertIn("600", self.html)
        self.assertIn("FLEET_STATUS_ACTIVE_WINDOW_SEC", self.html)

    def test_rows_carry_filter_tags(self):
        self.assertIn('data-state="failed problem"', self.html)
        self.assertIn('data-state="working stale"', self.html)
        self.assertIn('data-state="done"', self.html)
        self.assertIn('data-state="idle"', self.html)

    def test_record_from_an_older_broadcast_is_labelled(self):
        self.assertIn("Earlier command", self.html)

    def test_provenance_lists_the_files_read(self):
        for name in (C.SWITCH_COMMAND_FILENAME, C.RELOAD_COMMAND_FILENAME,
                     C.FLEET_STATUS_DIRNAME + "/", C.LAMP_STATUS_DIRNAME + "/",
                     C.STYRIA_SETTINGS_DIRNAME + "/"):
            self.assertIn(name, self.html)


class TestEscaping(unittest.TestCase):
    def test_html_in_a_detail_string_is_escaped(self):
        board = M.Board(config_dir="/x", now=NOW)
        row = M.CharRow(server="TestServer", char="Villain", role="Farm")
        row.fleet = M.FleetRecord(
            char="Villain", op="switch", cmd_id=1, target="Job", status="failed",
            step="ABORTED", detail='<img src=x onerror="alert(1)">', ts=NOW - 5,
        )
        row.state, row.state_label, row.detail, row.severity = "failed", "Failed", row.fleet.detail, 0
        board.roster = [row]
        page = R.render_html(board)
        self.assertNotIn("<img src=x", page)
        self.assertIn("&lt;img src=x", page)

    def test_character_name_with_markup_is_escaped(self):
        board = M.Board(config_dir="/x", now=NOW)
        board.roster = [M.CharRow(server="TestServer", char="<b>bad</b>", role="Stall")]
        board.roster[0].state = "idle"
        board.roster[0].state_label = "No report"
        page = R.render_html(board)
        self.assertNotIn("<b>bad</b>", page)
        self.assertIn("&lt;b&gt;bad&lt;/b&gt;", page)


class TestMissingFolders(unittest.TestCase):
    """A Config copy without the status folders must say so, not look healthy."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fleetboard-partial-")
        cfg = self.tmp
        with open(os.path.join(cfg, "TestServer_A.N.json"), "w") as fh:
            fh.write("{}")
        with open(os.path.join(cfg, "TestServer_A.Job.json"), "w") as fh:
            fh.write("{}")
        self.board = build_board(cfg, now=NOW)
        self.html = R.render_html(self.board)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_folders_are_reported_missing(self):
        self.assertFalse(self.board.fleet_dir_present)
        self.assertFalse(self.board.lamp_dir_present)
        self.assertFalse(self.board.settings_dir_present)
        self.assertIn("does not contain", self.html)
        self.assertIn("not a live reading of the fleet", self.html)

    def test_no_per_row_settings_flag_when_the_folder_is_absent(self):
        self.assertNotIn("No settings file", self.html)

    def test_roster_is_still_read(self):
        self.assertEqual(self.board.expected_total, 1)
        self.assertEqual(self.board.roster[0].state, "idle")

    def test_header_says_a_default_is_a_default(self):
        self.assertIn("(default)", self.html)

    def test_job_schedule_is_read_when_present(self):
        path = os.path.join(self.tmp, "AutoStyria_JobSchedule.json")
        with open(path, "w") as fh:
            fh.write(json.dumps({"enabled": True, "job_start_hm": "21:00",
                                 "return_n_hm": "17:00", "last_fired_key": "x",
                                 "manual_override_key": "", "updated_at": 1.0}))
        board = build_board(self.tmp, now=NOW)
        self.assertTrue(board.job_schedule.present)
        self.assertTrue(board.job_schedule.enabled)
        self.assertEqual(board.job_schedule.job_start_hm, "21:00")


class TestRedaction(FixtureCase):
    def test_names_are_replaced_everywhere_and_numbers_are_kept(self):
        from fleetboard.build import redact_board
        board = redact_board(build_board(self.cfg, now=NOW))
        page = R.render_html(board)
        for name in ("Alpha", "Hotel", "Delta", "TestServer", "Stall1"):
            self.assertNotIn(name, page)
        self.assertIn("Char 01", page)
        self.assertIn("Server A", page)
        # the data itself is unchanged
        self.assertEqual(board.counts()["failed"], 1)
        self.assertEqual(board.counts()["total"], 11)
        self.assertIn("Bag full - cannot continue", page)
        self.assertTrue(board.redacted)

    def test_redaction_covers_the_command_initiator_and_notes(self):
        from fleetboard.build import redact_board
        board = redact_board(build_board(self.cfg, now=NOW))
        self.assertNotIn("Alpha", board.switch_command.initiator)
        for problem in board.problems:
            self.assertNotIn("TestServer", problem)


class TestClockSkew(FixtureCase):
    def test_a_record_from_the_future_is_not_reported_as_fresh(self):
        from fleetboard.build import _derive_row
        row = M.CharRow(server="TestServer", char="B", role="Farm")
        row.fleet = M.parse_fleet_record({
            "char": "B", "op": "switch", "cmd_id": 9, "target": "Job",
            "status": "done", "step": "DONE", "detail": "", "ts": NOW + 86400,
        })
        _derive_row(row, NOW, "2026-12-14", {})
        self.assertFalse(row.fresh)
        self.assertEqual(row.age_sec, 0.0)
        self.assertIn("Clock mismatch", row.flags)

    def test_a_replay_in_the_past_does_not_show_a_healthy_fleet(self):
        board = build_board(self.cfg, now=NOW - 400 * 86400)
        self.assertGreater(board.counts()["stale"], 0)
        self.assertTrue(all(not row.fresh for row in board.roster if row.fleet))


class TestUnknownVocabulary(FixtureCase):
    def test_an_unexpected_status_does_not_crash_or_lie(self):
        rec = M.parse_fleet_record({
            "char": "X", "op": "switch", "cmd_id": 5, "target": "Job",
            "status": "queued", "step": "WAIT_STAGGER", "detail": "", "ts": NOW - 3,
        })
        row = M.CharRow(server="TestServer", char="X", role="Farm")
        row.fleet = rec
        from fleetboard.build import _derive_row
        _derive_row(row, NOW, "2026-12-14", {})
        self.assertEqual(row.state, "unknown")
        self.assertEqual(row.state_label, "Unknown status")
        self.assertEqual(row.step_label, "Queue")


class TestEmptyAndBroken(unittest.TestCase):
    def test_empty_directory_renders_an_explanation(self):
        empty = tempfile.mkdtemp(prefix="fleetboard-empty-")
        try:
            board = build_board(empty, now=NOW)
            page = R.render_html(board)
            self.assertIn("No accounts found", page)
            self.assertTrue(board.problems)
        finally:
            shutil.rmtree(empty, ignore_errors=True)

    def test_non_object_json_is_unreadable_not_fatal(self):
        tmp = tempfile.mkdtemp(prefix="fleetboard-bad-")
        try:
            cfg = os.path.join(tmp, "Config")
            os.makedirs(os.path.join(cfg, "AutoStyria_FleetStatus"))
            with open(os.path.join(cfg, "TestServer_A.N.json"), "w") as fh:
                fh.write("{}")
            with open(os.path.join(cfg, "AutoStyria_FleetStatus", "A.json"), "w") as fh:
                fh.write("[1, 2, 3]")
            board = build_board(cfg, now=NOW)
            self.assertEqual(board.roster[0].state, "unknown")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_missing_config_dir_is_reported(self):
        board = build_board("/nope/not/here", now=NOW)
        self.assertTrue(board.problems)
        self.assertIn("does not exist", board.problems[0])


class TestCli(FixtureCase):
    def test_writes_page_and_json_and_leaves_the_config_untouched(self):
        before = _snapshot(self.cfg)
        out_dir = tempfile.mkdtemp(prefix="fleetboard-out-")
        try:
            html_path = os.path.join(out_dir, "board.html")
            json_path = os.path.join(out_dir, "board.json")
            code = cli.main([
                "--config-dir", self.cfg, "--out", html_path,
                "--json", json_path, "--now", str(NOW), "--quiet",
            ])
            self.assertEqual(code, 0)
            self.assertTrue(os.path.getsize(html_path) > 5000)
            with open(json_path, encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual(data["roster"]["total"], 11)
            self.assertEqual(data["counts"]["failed"], 1)
            self.assertEqual(len(data["summaries"]), 2)
            self.assertEqual(data["windows"]["fleet_status_active_sec"], 240.0)
        finally:
            shutil.rmtree(out_dir, ignore_errors=True)

        after = _snapshot(self.cfg)
        self.assertEqual(before, after, "the board changed the phBot Config folder")

    def test_missing_directory_exits_2(self):
        self.assertEqual(cli.main(["--config-dir", "/nope/not/here", "--quiet"]), 2)

    def test_now_accepts_iso_and_epoch(self):
        from datetime import datetime
        self.assertAlmostEqual(
            cli._parse_now("2026-12-14T00:00:00"),
            datetime.fromisoformat("2026-12-14T00:00:00").timestamp(), places=3)
        self.assertEqual(cli._parse_now("1765600000"), 1765600000.0)
        self.assertIsNone(cli._parse_now(None))


if __name__ == "__main__":
    unittest.main(verbosity=2)
