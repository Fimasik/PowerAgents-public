"""Budget, limit and recovery contract of tools/pa/wave.py (PRD-031).

Transcripts are written at test time under a temporary projects directory
(PA_PROJECTS_DIR), with `cwd` set to the PRD's temporary worktree.
"""
import datetime
import json
import os
import re
import tempfile
import time
from pathlib import Path

from test_wave import WaveCase

UTC = datetime.timezone.utc


def iso(epoch):
    return datetime.datetime.fromtimestamp(epoch, UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")


class BudgetCase(WaveCase):
    def setUp(self):
        super().setUp()
        self.projects = Path(tempfile.mkdtemp(dir=self.tmp.name))
        self.auto_retry = False

    def wave(self, *args, env=None):
        extra = {"PA_PROJECTS_DIR": str(self.projects),
                 "PA_FAKE_AUTO_RETRY": "1" if self.auto_retry else "0"}
        extra.update(env or {})
        return super().wave(*args, env=extra)

    # transcripts
    def write_transcript(self, cwd, name, records, mtime=None):
        d = self.projects / re.sub(r"[^A-Za-z0-9]", "-", str(cwd))
        d.mkdir(parents=True, exist_ok=True)
        path = d / ("%s.jsonl" % name)
        path.write_text("".join(json.dumps(r) + "\n" for r in records))
        if mtime:
            os.utime(str(path), (mtime, mtime))
        return path

    def request(self, cwd, sid, at, mid, output=100, context=0, model="claude-opus-5-5"):
        return {"type": "assistant", "sessionId": sid, "cwd": str(cwd), "timestamp": iso(at),
                "isSidechain": False,
                "message": {"id": mid, "model": model, "role": "assistant",
                            "usage": {"input_tokens": 0, "output_tokens": output,
                                      "cache_read_input_tokens": max(context - output, 0),
                                      "cache_creation_input_tokens": 0}}}

    def limit(self, cwd, sid, at, reset, kind="five_hour"):
        return {"type": "assistant", "sessionId": sid, "cwd": str(cwd), "timestamp": iso(at),
                "isSidechain": False, "isApiErrorMessage": True, "error": "rate_limit",
                "apiErrorParams": {"rate_limit_info": {"status": "rejected", "resetsAt": int(reset),
                                                       "rateLimitType": kind}},
                "message": {"id": "syn-%s" % sid, "model": "<synthetic>", "role": "assistant",
                            "usage": {"input_tokens": 0, "output_tokens": 0},
                            "content": [{"type": "text",
                                         "text": "You've hit your limit · resets soon"}]}}

    def spend(self, usd):
        """Opus output tokens worth `usd`, one minute ago, in an unrelated project."""
        now = time.time()
        tokens = int(round(usd * 1e6 / 20.0))
        self.write_transcript("/spend", "spend", [self.request("/spend", "spend", now - 60,
                                                               "m-spend", output=tokens)])

    def session_hits_limit(self, num, context=1000, reset_in=-60, kind="five_hour"):
        """The PRD's session stopped at a limit: transcript in its worktree, launcher says failed."""
        ev = [e for e in self.events("launched") + self.events("relaunched") if e["prd"] == num][-1]
        now = time.time()
        sid = "sess-%03d" % num
        self.write_transcript(ev["worktree"], sid, [
            self.request(ev["worktree"], sid, now - 120, "m-%d" % num, context=context),
            self.limit(ev["worktree"], sid, now - 100, now + reset_in, kind)])
        state = {}
        path = self.state / "fake-state.json"
        if path.exists():
            state = json.loads(path.read_text())
        state[ev["session"]] = "failed"
        self.set_fake_state(state)
        return ev

    def budget(self, **kw):
        self.config["budget"] = dict({"window_usd": 10, "reserve_pct": 20}, **kw)
        self.write_config()

    def ops(self, op):
        path = self.state / "fake.jsonl"
        calls = [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []
        return [c for c in calls if c["op"] == op]

    def start(self, *nums):
        for num in nums:
            self.add_prd(num, slug="t%d" % num, touch="[src/p%d.py]" % num)
        self.commit()
        r = self.wave("tick")
        self.assertEqual(r.returncode, 0, r.stderr)


class Budget(BudgetCase):
    def test_launch_blocked_at_the_reserve_line(self):
        self.budget()
        self.spend(8.0)  # 10 x (1 - 20 %)
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [])

    def test_launch_allowed_below_the_reserve_line(self):
        self.budget()
        self.spend(7.9)
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [30])

    def test_budget_hold_written_once_per_window(self):
        self.budget()
        self.spend(9.0)
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        self.wave("tick")
        self.assertEqual(len(self.events("budget_hold")), 1)

    def test_no_budget_key_means_no_gate(self):
        self.spend(500.0)
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [30])

    def test_status_shows_spend_and_budget(self):
        self.budget()
        self.spend(5.0)
        out = self.wave("status").stdout
        self.assertIn("budget: $5.00 / $10.00", out)


class Limit(BudgetCase):
    def test_limit_hit_blocks_launches_and_relaunches_until_reset(self):
        self.start(30)
        self.session_hits_limit(30, reset_in=3600)
        self.add_prd(31, slug="t31", touch="[src/p31.py]")
        self.commit()
        self.wave("tick")
        hits = self.events("limit_hit")
        self.assertEqual([h["prd"] for h in hits], [30])
        self.assertIn("reset_at", hits[0])
        self.assertEqual(self.launched_ids(), [30])
        self.assertEqual(self.events("relaunched"), [])
        r = self.wave("relaunch", "30")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("limit", r.stderr)

    def test_small_context_without_launcher_retry_is_resumed(self):
        self.start(30)
        ev = self.session_hits_limit(30, context=20000)
        self.wave("tick")
        resumes = self.ops("resume")
        self.assertEqual([c["session"] for c in resumes], [ev["session"]])
        self.assertIn("usage limit has reset", resumes[0]["text"])
        rec = self.events("recovered")
        self.assertEqual((rec[0]["how"], rec[0]["context"]), ("resume", 20000))
        self.assertEqual(self.events("relaunched"), [])

    def test_small_context_with_auto_retrying_launcher_sends_nothing(self):
        self.auto_retry = True
        self.start(30)
        self.session_hits_limit(30, context=20000)
        self.wave("tick")
        self.assertEqual(self.ops("resume"), [])
        self.assertEqual(self.ops("archive"), [])
        self.assertEqual(self.events("recovered")[0]["how"], "resume")

    def test_large_context_is_archived_and_relaunched_fresh(self):
        self.start(30)
        ev = self.session_hits_limit(30, context=150000)
        self.wave("tick")
        self.assertIn(ev["session"], [c["session"] for c in self.ops("archive")])
        self.assertEqual(len(self.events("relaunched")), 1)
        self.assertEqual(self.events("recovered")[0]["how"], "fresh")
        self.assertEqual(self.ops("resume"), [])

    def test_large_context_with_auto_retry_is_archived_before_the_reset(self):
        self.auto_retry = True
        self.start(30)
        ev = self.session_hits_limit(30, context=150000, reset_in=3600)
        self.wave("tick")
        self.assertEqual([c["session"] for c in self.ops("archive")], [ev["session"]])
        self.assertEqual(len(self.spawns()), 1)  # the launch only; fresh start waits for reset

    def test_transcript_found_by_worktree_path_newest_first(self):
        self.start(30)
        ev = self.session_hits_limit(30, context=1000, reset_in=3600)
        wt = ev["worktree"]
        now = time.time()
        # newer transcript of the same worktree ends normally; a foreign project ends at a limit
        self.write_transcript(wt, "sess-newer", [self.request(wt, "sess-newer", now - 10, "m-n")],
                              mtime=now + 5)
        self.write_transcript("/elsewhere", "sess-x", [
            self.limit("/elsewhere", "sess-x", now - 5, now + 3600)], mtime=now + 10)
        self.wave("tick")
        self.assertEqual(self.events("limit_hit"), [])
        self.assertEqual(len(self.events("stalled")), 1)

    def test_one_recovery_per_tick(self):
        self.start(30, 31)
        self.session_hits_limit(30, context=1000)
        self.session_hits_limit(31, context=1000)
        self.wave("tick")
        self.assertEqual([e["prd"] for e in self.events("recovered")], [30])
        self.wave("tick")
        self.assertEqual([e["prd"] for e in self.events("recovered")], [30, 31])

    def test_fresh_recovery_is_not_repeated_when_the_new_session_stalls(self):
        self.start(30)
        self.session_hits_limit(30, context=150000)
        self.wave("tick")
        new = self.events("relaunched")[0]["session"]
        state = json.loads((self.state / "fake-state.json").read_text())
        state[new] = "failed"  # stopped before writing a transcript of its own
        self.set_fake_state(state)
        self.wave("tick")
        self.wave("tick")
        self.assertEqual(len(self.events("relaunched")), 1)
        self.assertEqual(len(self.events("limit_hit")), 1)

    def idle_session(self, num, state, idle_s=7200, context=1000):
        ev = [e for e in self.events("launched") if e["prd"] == num][-1]
        now = time.time()
        self.write_transcript(ev["worktree"], "sess-idle", [
            self.request(ev["worktree"], "sess-idle", now - idle_s, "m-idle", context=context)])
        self.set_fake_state({ev["session"]: state})
        return ev

    def test_relaunch_of_a_small_session_idle_past_the_cache_ttl_resumes_it(self):
        self.start(30)
        ev = self.idle_session(30, "idle")
        r = self.wave("relaunch", "30")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([c["session"] for c in self.ops("resume")], [ev["session"]])
        self.assertEqual(self.events("relaunched"), [])
        self.assertEqual(self.events("recovered")[0]["how"], "resume")

    def test_relaunch_of_a_gone_idle_session_starts_fresh(self):
        self.start(30)
        self.idle_session(30, "gone")
        r = self.wave("relaunch", "30")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.ops("resume"), [])
        self.assertEqual(len(self.events("relaunched")), 1)

    def test_relaunch_within_the_cache_ttl_starts_fresh(self):
        self.start(30)
        self.idle_session(30, "idle", idle_s=600)
        self.wave("relaunch", "30")
        self.assertEqual(self.ops("resume"), [])
        self.assertEqual(len(self.events("relaunched")), 1)

    def test_weekly_limit_holds_everything_until_release_all(self):
        self.start(30)
        self.session_hits_limit(30, context=1000, kind="seven_day", reset_in=3 * 86400)
        self.add_prd(31, slug="t31", touch="[src/p31.py]")
        self.commit()
        self.wave("tick")
        self.wave("tick")
        self.assertEqual(len(self.events("held_all")), 1)
        self.assertEqual(self.events("recovered"), [])
        self.assertEqual(self.launched_ids(), [30])
        r = self.wave("release", "--all")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.wave("tick")
        self.assertEqual(len(self.events("recovered")), 1)
        self.assertEqual(self.launched_ids(), [30, 31])


if __name__ == "__main__":
    import unittest
    unittest.main()
