"""Contract tests for tools/pa/usage.py on hand-written synthetic transcripts.

Fixture costs (USD per million tokens from tools/pa/prices.json):
  msg_a1 opus-5-5    100 in, 1000 out, 10000 5m write      = 0.0704
  msg_a2 opus-5-5    10 in, 500 out, 10000 read, 2000 1h   = 0.02804 (written twice)
  msg_a3 opus-5-5    5 in, 100 out, 12000 read             = 0.00442
  msg_s1 sonnet-5-5  sub-agent of sess-0001, 5000 5m write = 0.0146
  msg_b1 sonnet-5-5  1000 out, 4000 write without breakdown = 0.02
  msg_u1 unknown model                                      = unpriced
  msg_old sonnet-4-6 in 2020                                = 3.0
"""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "usage.py"
FIX = HERE / "fixtures" / "transcripts"
NOON = "2026-12-01T12:00:00+00:00"

sys.path.insert(0, str(HERE.parent))


def cli(*args):
    proc = subprocess.run([sys.executable, str(SCRIPT)] + list(args) + ["--projects-dir", str(FIX)],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          universal_newlines=True)
    return proc


def cli_json(*args):
    proc = cli(*(list(args) + ["--json"]))
    if proc.returncode != 0:
        raise AssertionError(proc.stderr)
    return json.loads(proc.stdout)


class Cost(unittest.TestCase):
    def test_known_request_cost_equals_hand_computed_value(self):
        import usage
        prices = usage.load_prices()
        req = {"model": "claude-opus-5-5", "input": 100, "output": 1000, "cache_read": 0,
               "cw5": 10000, "cw1h": 0}
        self.assertAlmostEqual(usage.request_cost(req, prices), 0.0704, places=9)

    def test_one_hour_and_five_minute_writes_are_priced_differently(self):
        import usage
        prices = usage.load_prices()
        five = {"model": "claude-sonnet-5-5", "input": 0, "output": 0, "cache_read": 0,
                "cw5": 1000000, "cw1h": 0}
        hour = dict(five, cw5=0, cw1h=1000000)
        self.assertAlmostEqual(usage.request_cost(five, prices), 2.5)
        self.assertAlmostEqual(usage.request_cost(hour, prices), 4.0)

    def test_version_newer_than_the_table_is_priced_as_the_newest_of_its_family(self):
        import usage
        rows = {k: {"input": n} for n, k in enumerate(
            ["claude-opus-4", "claude-opus-5", "claude-opus-5-5", "claude-opus-5-10"])}
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            for model in ("claude-opus-5-11", "claude-opus-6", "claude-opus-6"):
                self.assertIs(usage.price_of(model, rows), rows["claude-opus-5-10"])
        self.assertEqual(err.getvalue().count("claude-opus-6 is not in prices.json"), 1)

    def test_known_and_older_versions_keep_the_longest_prefix(self):
        import usage
        rows = {k: {"input": n} for n, k in enumerate(
            ["claude-opus-4", "claude-opus-5", "claude-opus-5-5"])}
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            for model, key in (("claude-opus-4-8", "claude-opus-4"),
                               ("claude-opus-4-5-20251101", "claude-opus-4"),
                               ("claude-opus-5-20260101", "claude-opus-5"),
                               ("claude-opus-5-5", "claude-opus-5-5"),
                               ("claude-opus-5-5-20260901", "claude-opus-5-5")):
                self.assertIs(usage.price_of(model, rows), rows[key], model)
            self.assertIsNone(usage.price_of("claude-newfamily-1", rows))
        self.assertEqual(err.getvalue(), "")

    def test_unknown_model_is_flagged_not_priced_as_zero(self):
        d = cli_json("window", "--hours", "5", "--now", NOON)
        self.assertTrue(d["by_model"]["claude-unknown-9"]["unpriced"])
        self.assertIsNone(d["by_model"]["claude-unknown-9"]["usd"])
        self.assertEqual(d["unpriced_requests"], 1)


class Journal(unittest.TestCase):
    def test_duplicate_message_id_counted_once(self):
        d = cli_json("session", "sess-0001")
        self.assertEqual(d["requests"], 4)  # a1, a2 (twice in the file), a3, sub-agent s1

    def test_subagent_spend_added_to_its_parent_session(self):
        d = cli_json("session", "sess-0001")
        self.assertAlmostEqual(d["usd"], 0.0704 + 0.02804 + 0.00442 + 0.0146, places=9)

    def test_window_excludes_requests_older_than_the_window(self):
        d = cli_json("window", "--hours", "5", "--now", NOON)
        self.assertAlmostEqual(d["window_usd"], 0.0704 + 0.02804 + 0.00442 + 0.0146, places=9)
        self.assertNotIn("claude-sonnet-4-6", d["by_model"])
        wide = cli_json("window", "--hours", "100000", "--now", NOON)
        self.assertIn("claude-sonnet-4-6", wide["by_model"])

    def test_corrupt_line_is_skipped(self):
        proc = cli("session", "sess-0001", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("skipped", proc.stderr)

    def test_empty_projects_dir_reports_zero(self):
        empty = tempfile.mkdtemp()
        try:
            proc = subprocess.run([sys.executable, str(SCRIPT), "window", "--json",
                                   "--projects-dir", empty], stdout=subprocess.PIPE,
                                  universal_newlines=True)
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(json.loads(proc.stdout)["window_usd"], 0)
        finally:
            shutil.rmtree(empty)


class Limits(unittest.TestCase):
    def test_limits_extract_the_reset_time(self):
        d = cli_json("limits")
        resets = {h["reset_at"]: h for h in d["hits"]}
        self.assertIn("2026-12-01T15:00:00+00:00", resets)  # structured resetsAt
        hit = resets["2026-12-01T15:00:00+00:00"]
        self.assertEqual(hit["kind"], "five_hour")
        self.assertAlmostEqual(hit["window_usd"], 0.11746, places=9)

    def test_limit_text_without_structured_fields_is_parsed(self):
        d = cli_json("limits")
        resets = [h["reset_at"] for h in d["hits"]]
        # 23:15 UTC = 00:15 in Warsaw; the next 2am there is 01:00 UTC
        self.assertIn("2026-12-02T01:00:00+00:00", resets)

    def test_unrecognised_limit_like_ending_is_reported(self):
        d = cli_json("limits")
        self.assertEqual([u["session"] for u in d["unrecognised"]], ["sess-0004"])
        self.assertIn("unrecognised", cli("limits").stdout)


class Resume(unittest.TestCase):
    def test_resume_cost_warm_is_below_cold(self):
        d = cli_json("session", "sess-0001", "--resume-cost", "--now", NOON)
        self.assertEqual(d["last_context"], 5 + 12000 + 100)
        self.assertLess(d["warm_usd"], d["cold_usd"])
        self.assertAlmostEqual(d["cold_usd"], 12105 * 8.0 / 1e6, places=9)  # session wrote 1 h
        self.assertEqual(d["age_s"], 109 * 60)  # 10:11 -> 12:00

    def test_first_request_reports_the_prompt_size(self):
        d = cli_json("session", "sess-0001", "--first-request")
        self.assertEqual(d["first_request"]["prompt_tokens"], 100 + 10000)


class Grouping(unittest.TestCase):
    def test_by_command_attributes_a_subagent_to_the_dispatching_command(self):
        d = cli_json("by-command", "--since", "100000d")
        self.assertAlmostEqual(d["/ship"]["usd"], 0.0704 + 0.02804 + 0.0146, places=9)
        self.assertAlmostEqual(d["(none)"]["usd"], 0.00442 + 0.02 + 3.0, places=9)

    def test_by_prd_joins_sessions_through_the_worktree_of_launch_events(self):
        tmp = tempfile.mkdtemp()
        try:
            events = Path(tmp) / "events.jsonl"
            events.write_text(json.dumps({"ts": "2026-12-01T10:00:00", "prd": 31,
                                          "event": "launched", "session": "thr_x",
                                          "worktree": "/work/proj-a"}) + "\n")
            d = cli_json("by-prd", "--events", str(events))
            self.assertAlmostEqual(d["31"]["usd"], 0.11746, places=9)
            self.assertEqual(d["31"]["sessions"], ["sess-0001"])
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
