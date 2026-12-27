"""Owner-started pools of tools/pa/wave.py (PRD-056).

A PRD launches only as a member of a pool the owner started (`wave.py start`) from a control
thread; the pool ends when nothing of it is left to do, and then the controller stops.
"""
import argparse
import contextlib
import datetime
import io
import json
import os
import shutil
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from test_wave import SCRIPT, clean_env
from test_wave_ops import OpsCase, pa_wave

F = {"PA_SCHEDULE_ADAPTER": "fake", "BB_THREAD_ID": "thr_ctl"}


class PoolCase(OpsCase):
    def ops(self, op):
        path = self.state / "fake.jsonl"
        rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()] \
            if path.exists() else []
        return [r for r in rows if r.get("op") == op]

    def sched(self):
        return (self.state / "schedule" / "fake").exists()

    def control(self):
        path = self.state / "control"
        return path.read_text().strip() if path.exists() else None

    def idle_all(self):
        """Every spawned session has ended its turn."""
        self.set_fake_state({sp["session"]: "idle" for sp in self.spawns()})

    def journal(self, num, event, **payload):
        ev = {"ts": datetime.datetime.now().isoformat(timespec="seconds"), "prd": num,
              "event": event}
        ev.update(payload)
        with open(str(self.state / "events.jsonl"), "a") as fh:
            fh.write(json.dumps(ev) + "\n")


class NoPool(PoolCase):
    def test_tick_without_a_pool_launches_nothing(self):
        self.add_prd(30)
        self.commit()
        self.ok("tick", env=F)
        self.assertEqual(self.launched_ids(), [])
        self.assertEqual(self.spawns(), [])

    def test_attach_alone_starts_nothing(self):
        self.add_prd(30)
        self.commit()
        self.ok("attach", env=F)
        self.ok("tick", env=F)
        self.ok("tick", env=F)
        self.assertEqual(self.launched_ids(), [])
        self.assertFalse(self.sched())

    def test_dry_run_without_a_pool_says_what_a_start_would_take(self):
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, slug="draft", status="draft", touch="[src/b.py]")
        self.commit()
        out = self.ok("tick", "--dry-run", env=F)
        self.assertIn("start", out)
        self.assertIn("030", out)
        self.assertNotIn("031", out)
        self.assertEqual(self.launched_ids(), [])


class Start(PoolCase):
    def test_start_takes_only_what_is_ready_at_that_moment(self):
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, slug="draft", status="draft", touch="[src/b.py]")
        self.commit()
        self.ok("start", env=F)
        self.assertEqual(self.launched_ids(), [30])
        self.assertEqual(self.events("pool_started")[0]["ids"], [30])
        self.assertTrue(self.sched())
        self.assertEqual(self.control(), "thr_ctl")
        # made ready after the start: not this pool's
        path = self.root / "product/prd/031_draft.md"
        path.write_text(path.read_text().replace("status: draft", "status: ready"))
        self.add_prd(32, slug="late", touch="[src/c.py]")
        self.commit("late")
        self.ok("tick", env=F)
        self.assertEqual(self.launched_ids(), [30])

    def test_start_on_an_active_pool_adds_what_is_ready_now(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        self.add_prd(31, slug="more", touch="[src/b.py]")
        self.commit("more")
        self.ok("start", env=F)
        self.assertEqual(self.launched_ids(), [30, 31])
        self.assertEqual(len(self.ops("tell")), 0)

    def test_needs_inside_the_pool_wait_for_the_member(self):
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, needs="[30]", touch="[src/b.py]")
        self.commit()
        self.ok("start", env=F)
        self.assertEqual(self.launched_ids(), [30])
        self.assertEqual(self.events("pool_started")[0]["ids"], [30, 31])
        self.ok("tick", env=F)
        self.assertTrue(self.sched())  # 31 can still launch: the pool is open
        self.land(30)
        self.ok("tick", env=F)
        self.assertEqual(self.launched_ids(), [30, 31])

    def test_start_outside_bb_needs_a_control_name(self):
        self.add_prd(30)
        self.commit()
        env = {"PA_SCHEDULE_ADAPTER": "fake"}
        r = self.wave("start", env=env)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("--control", r.stdout + r.stderr)
        self.assertFalse(self.sched())
        self.assertEqual(self.launched_ids(), [])
        self.assertIsNone(self.control())
        self.ok("start", "--control", "cli-owner", env=env)
        self.assertEqual(self.launched_ids(), [30])
        self.assertEqual(self.control(), "cli-owner")

    def test_empty_start_changes_nothing(self):
        self.add_prd(30, status="draft")
        self.commit()
        out = self.ok("start", env=F)
        self.assertIn("nothing", out.lower())
        self.assertFalse(self.sched())
        self.assertIsNone(self.control())
        self.assertEqual(self.events("pool_started"), [])

    def test_empty_start_with_work_in_flight_installs_the_schedule(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        self.ok("stop", env=F)
        self.wave("schedule", "remove", env=F)
        self.ok("start", env=F)  # 030 is still running: it must be landed
        self.assertTrue(self.sched())
        self.idle_all()  # PRD-059 Q3: a landing whose session still runs keeps the pool open
        self.land(30)
        self.ok("tick", env=F)
        self.assertFalse(self.sched())
        self.assertEqual(len(self.events("landed")), 1)


class PoolDone(PoolCase):
    def test_done_pool_reports_once_and_removes_marker_and_schedule(self):
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, slug="dep", needs="[29]", touch="[src/b.py]")
        self.commit()
        self.ok("start", env=F)
        self.idle_all()  # PRD-059 Q3: a landing whose session still runs keeps the pool open
        self.land(30)
        out = self.ok("tick", env=F)
        self.assertIn("pool done", out.lower())
        self.assertFalse(self.sched())
        self.assertIsNone(self.control())
        done = self.events("pool_done")
        self.assertEqual(len(done), 1)
        self.assertEqual(done[0]["shipped"], [30])
        self.assertEqual([r["prd"] for r in done[0]["not_started"]], [31])
        self.assertIn("29", done[0]["not_started"][0]["reason"])
        tells = self.ops("tell")
        self.assertEqual(len(tells), 1)
        self.assertEqual(tells[0]["session"], "thr_ctl")
        self.assertIn("030", tells[0]["text"])
        self.assertIn("031", tells[0]["text"])
        self.ok("tick", env=F)
        self.assertEqual(len(self.ops("tell")), 1)
        self.assertEqual(len(self.events("pool_done")), 1)

    def test_stalled_with_a_pending_limit_keeps_the_pool_open(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        reset = (datetime.datetime.now(datetime.timezone.utc)
                 + datetime.timedelta(hours=2)).isoformat(timespec="seconds")
        self.journal(30, "stalled", session=sess, reason="failed")
        self.journal(30, "limit_hit", session=sess, reset_at=reset, kind="five_hour",
                     context=1000, transcript="x", archived=False)
        self.set_fake_state({sess: "failed"})
        self.ok("tick", env=F)
        self.ok("tick", env=F)
        self.assertTrue(self.sched())
        self.assertEqual(self.events("pool_done"), [])
        self.assertEqual(self.ops("tell"), [])

    def test_a_plain_stall_ends_the_pool_and_is_reported(self):
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, slug="same", touch="[src/a.py]")  # waits for 030's touch
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        self.set_fake_state({sess: "failed"})
        self.ok("tick", env=F)
        self.assertFalse(self.sched())
        done = self.events("pool_done")[0]
        self.assertEqual([r["prd"] for r in done["stalled"]], [30])
        self.assertEqual([r["prd"] for r in done["not_started"]], [31])
        self.assertEqual(self.launched_ids(), [30])


class Stop(PoolCase):
    def test_soft_stop_lets_running_work_land_then_ends(self):
        self.config["max_running"] = 1
        self.write_config()
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, slug="u", touch="[src/b.py]")
        self.commit()
        self.ok("start", env=F)
        self.ok("stop", env=F)
        self.assertEqual(len(self.events("pool_stopped")), 1)
        self.ok("tick", env=F)
        self.assertTrue(self.sched())
        self.idle_all()  # PRD-059 Q3: a landing whose session still runs keeps the pool open
        self.land(30)
        self.ok("tick", env=F)
        self.assertEqual(self.launched_ids(), [30])
        self.assertFalse(self.sched())
        self.assertIsNone(self.control())
        self.assertEqual(len(self.ops("tell")), 1)

    def test_hard_stop_stops_sessions_and_nothing_relaunches(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        self.ok("stop", "--hard", env=F)
        self.assertEqual([o["session"] for o in self.ops("stop")], [sess])
        self.assertFalse(self.sched())
        self.assertIsNone(self.control())
        self.assertEqual(self.events("needs_human")[0]["reason"], "hard stop")
        self.assertTrue((self.root / ".claude/worktrees/030").exists())
        self.assertIn("prd/030-task", self.git("branch", "--list", "prd/030-task"))
        self.set_fake_state({sess: "idle"})
        self.ok("start", env=F)
        self.ok("tick", env=F)
        self.assertEqual(len(self.spawns()), 1)
        self.assertEqual(self.ops("resume"), [])
        self.assertEqual(self.events("relaunched"), [])

    def test_hard_stop_skips_recovery_after_a_limit(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        past = (datetime.datetime.now(datetime.timezone.utc)
                - datetime.timedelta(hours=1)).isoformat(timespec="seconds")
        self.journal(30, "stalled", session=sess, reason="failed")
        self.journal(30, "limit_hit", session=sess, reset_at=past, kind="five_hour",
                     context=1000, transcript="x", archived=False)
        self.ok("stop", "--hard", env=F)
        self.ok("start", env=F)
        self.ok("tick", env=F)
        self.assertEqual(self.events("recovered"), [])
        self.assertEqual(self.ops("resume"), [])


class HardStopFailure(PoolCase):
    def test_a_failed_stop_is_reported_and_retried(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        path = self.state / "fake.jsonl"
        os.chmod(str(path), 0o444)  # the fake launcher's stop fails: it cannot record it
        try:
            r = self.wave("stop", "--hard", env=F)
        finally:
            os.chmod(str(path), 0o644)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(sess, r.stdout)
        self.assertEqual(len(self.events("needs_human")), 1)
        self.ok("stop", "--hard", env=F)  # again: the session that needs the owner is retried
        self.assertEqual([o["session"] for o in self.ops("stop")], [sess])
        self.assertEqual(len(self.events("needs_human")), 1)


class ReviewRound1(PoolCase):
    """Fix round 1 of PRD-056: one test per finding."""

    def test_r1_capacity_after_a_hard_stop(self):
        self.config["max_running"] = 1
        self.write_config()
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, slug="b", touch="[src/b.py]")
        self.commit()
        self.ok("start", env=F)
        self.ok("stop", "--hard", env=F)
        self.ok("start", env=F)  # 030 is left to the owner: it holds no slot
        self.assertEqual(self.launched_ids(), [30, 31])

    def stall_and_end(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        self.set_fake_state({sess: "failed"})
        self.ok("tick", env=F)
        self.assertEqual(len(self.events("pool_done")), 1)
        return sess

    def test_r2a_start_lands_a_stalled_prd_the_owner_revived(self):
        sess = self.stall_and_end()
        self.set_fake_state({sess: "running"})
        self.land(30)
        out = self.ok("start", env=F)
        self.assertNotIn("nothing is in flight", out)
        self.assertEqual(len(self.events("landed")), 1)

    def test_r2b_a_revived_session_keeps_the_next_pool_open(self):
        sess = self.stall_and_end()
        self.add_prd(31, slug="b", touch="[src/b.py]")
        self.commit("b")
        self.set_fake_state({sess: "running"})
        self.ok("start", env=F)
        self.assertEqual(self.launched_ids(), [30, 31])
        self.land(31, slug="b")
        self.ok("tick", env=F)
        self.assertEqual(len(self.events("pool_done")), 1)  # 030's session still runs
        self.assertTrue(self.sched())

    def test_r2c_start_cleans_up_a_deferred_landing(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        self.land(30)
        self.ok("tick", env=F)  # landed while running: cleanup deferred, pool done
        self.assertEqual(self.events("cleaned"), [])
        self.set_fake_state({sess: "idle"})
        self.ok("start", env=F)
        self.assertEqual(len(self.events("cleaned")), 1)
        self.assertFalse((self.root / ".claude/worktrees/030").exists())

    def test_r3_relaunch_with_no_pool_reopens_one_or_refuses(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        self.ok("stop", "--hard", env=F)
        self.set_fake_state({sess: "idle"})
        r = self.wave("relaunch", "30", env={"PA_SCHEDULE_ADAPTER": "fake"})
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("--control", r.stderr)
        self.ok("relaunch", "30", env=F)
        self.assertEqual(len(self.events("relaunched")), 1)
        self.assertTrue(self.sched())
        self.assertEqual(self.control(), "thr_ctl")
        self.assertEqual(self.spawns()[-1]["parent"], "thr_ctl")

    def test_r10_a_failed_relaunch_reopens_no_pool(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        self.ok("stop", "--hard", env=F)
        self.set_fake_state({sess: "idle"})
        shutil.rmtree(str(self.root / ".claude/worktrees/030"))  # the relaunch cannot work
        r = self.wave("relaunch", "30", env=F)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("missing", r.stderr)
        self.assertEqual(len(self.events("pool_started")), 1)
        self.assertEqual(self.events("relaunched"), [])
        self.assertFalse(self.sched())
        self.assertIsNone(self.control())

    def test_r3_release_says_a_start_is_needed(self):
        self.add_prd(30)
        self.commit()
        self.ok("hold", "30")
        self.assertIn("wave.py start", self.ok("release", "30", env=F))

    def test_r4_stop_does_not_wait_for_the_tick_lock(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        lock = self.state / "lock"
        lock.mkdir()
        (lock / "owner").write_text("%d\n" % os.getpid())  # a live tick holds it
        t0 = time.time()
        self.ok("stop", "--hard", env=F)
        self.assertLess(time.time() - t0, 30)
        self.assertEqual([o["session"] for o in self.ops("stop")], [sess])

    def test_r4_a_stop_during_a_tick_is_honoured_before_a_launch(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        events = self.state / "events.jsonl"
        self.state.mkdir(parents=True)
        (self.state / "control").write_text("thr_ctl\n")
        self.journal(0, "pool_started", ids=[30], flight=[], control="thr_ctl")
        ctx = self.ctx()
        pool = pa_wave.pool_state(pa_wave.read_events(ctx))
        self.journal(0, "pool_stopped")  # after the tick read the pool
        prds = pa_wave.load_prds(ctx)
        rt = pa_wave.fold(pa_wave.read_events(ctx))
        wave = pa_wave.wave_state([])
        pa_wave.launch_members(ctx, None, False, prds, rt, wave, pool["ids"])
        self.assertEqual(self.launched_ids(), [])
        self.assertTrue(events.exists())

    def ctx(self):
        with mock.patch.dict(os.environ, {"PA_SCHEDULE_ADAPTER": "fake", "PA_FREE_GB": "100"}):
            cwd = os.getcwd()
            os.chdir(str(self.root))
            try:
                return pa_wave.Ctx(self.root)
            finally:
                os.chdir(cwd)

    def test_r5_a_schedule_of_a_newer_pool_is_never_removed(self):
        self.add_prd(30)
        self.commit()
        self.ok("schedule", "install", env=F)
        ctx = self.ctx()
        self.journal(0, "pool_done")
        self.journal(0, "pool_started", ids=[], flight=[], control="thr_ctl")  # a new start
        ctx.end_schedule = True
        with mock.patch.dict(os.environ, {"PA_SCHEDULE_ADAPTER": "fake"}), \
                mock.patch("sys.stdout"):
            self.assertTrue(pa_wave.finish_schedule(ctx))
        self.assertTrue(self.sched())

    def test_r6_detach_stops_the_pool_and_attach_does_not_restart_it(self):
        self.config["max_running"] = 1
        self.write_config()
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, slug="b", touch="[src/b.py]")
        self.commit()
        self.ok("start", env=F)
        self.ok("detach", env=F)
        self.ok("attach", env=F)
        self.idle_all()  # PRD-059 Q3: a landing whose session still runs keeps the pool open
        self.land(30)
        self.ok("tick", env=F)
        self.assertEqual(self.launched_ids(), [30])
        self.assertFalse(self.sched())
        done = self.events("pool_done")[0]
        self.assertEqual([r["prd"] for r in done["not_started"]], [31])

    def test_r7_a_scheduled_tick_with_no_pool_removes_its_schedule(self):
        self.ok("schedule", "install", env=F)
        self.assertIn("--scheduled", (self.state / "schedule/tick.sh").read_text())
        self.ok("tick", env=F)  # by hand: the schedule is not touched
        self.assertTrue(self.sched())
        self.ok("tick", "--scheduled", env=F)
        self.assertFalse(self.sched())

    def test_r7_launchd_removes_the_plist_before_bootout_and_reports_failure(self):
        log = self.root.parent / "launchctl.log"
        self.stub("launchctl", "#!/bin/sh\nfor f in \"$HOME\"/Library/LaunchAgents/*.plist; do "
                  "test -e \"$f\" && p=present; done\necho \"$1 $2 ${p:-absent}\" >> %s\n"
                  "case \"$1\" in bootout) exit 5;; print) exit 0;; esac\nexit 0\n" % log)
        env = {"PA_SCHEDULE_ADAPTER": "launchd"}
        self.ok("schedule", "install", env=env)
        r = self.wave("schedule", "remove", env=env)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("still loaded", r.stderr)
        line = [l for l in log.read_text().splitlines() if l.startswith("bootout")][0]
        self.assertTrue(line.endswith("absent"), line)
        self.assertIn("/com.poweragents.wave.", line)

    def test_r9_a_launchd_job_left_loaded_stays_removable_and_keeps_the_warning(self):
        d = self.root.parent / "launchd"
        d.mkdir()
        self.stub("launchctl", "#!/bin/sh\nd=%s\necho \"$1\" >> $d/calls\ncase \"$1\" in\n"
                  "bootstrap) cp \"$3\" $d/loaded;;\n"
                  "bootout) test -e $d/ok || exit 5; rm -f $d/loaded;;\n"
                  "print) test -e $d/loaded || exit 113; cat $d/loaded;;\nesac\nexit 0\n" % d)
        env = {"PA_SCHEDULE_ADAPTER": "launchd"}
        self.ok("schedule", "install", env=env)
        self.journal(0, "note", schedule="left", reason="not removed: launchd")
        self.assertEqual(self.wave("schedule", "remove", env=env).returncode, 2)
        self.assertIn("loaded, its plist is gone", self.ok("schedule", "status", env=env))
        r = self.wave("schedule", "remove", env=env)  # the retry still reaches the job
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual((d / "calls").read_text().split().count("bootout"), 2)
        self.assertIn("schedule remove", self.ok("status", env=env))  # the warning stays
        (d / "ok").touch()
        self.ok("schedule", "remove", env=env)
        self.assertFalse((d / "loaded").exists())
        self.assertIn("not installed", self.ok("schedule", "status", env=env))
        self.assertNotIn("schedule remove", self.ok("status", env=env))  # gone: it clears

    def test_r7_a_failed_removal_at_pool_end_is_reported(self):
        self.add_prd(30)
        self.commit()
        self.ok("start", env=F)
        self.idle_all()  # PRD-059 Q3: a landing whose session still runs keeps the pool open
        self.land(30)
        os.chmod(str(self.state / "schedule"), 0o555)  # the fake schedule cannot be removed
        try:
            out = self.ok("tick", env=F)
        finally:
            os.chmod(str(self.state / "schedule"), 0o755)
        self.assertIn("SCHEDULE NOT REMOVED", out)
        self.assertIn("schedule remove", self.ok("status", env=F))

    def test_nit_start_on_a_running_pool_keeps_the_period(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        self.ok("schedule", "install", "--every", "300", env=F)
        self.ok("start", env=F)
        self.assertEqual((self.state / "schedule/fake").read_text().strip(), "300")

    def test_nit_a_member_set_back_to_draft_leaves_the_pool(self):
        self.config["max_running"] = 1
        self.write_config()
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, slug="b", touch="[src/b.py]")
        self.commit()
        self.ok("start", env=F)
        path = self.root / "product/prd/031_b.md"
        path.write_text(path.read_text().replace("status: ready", "status: draft"))
        self.commit("draft")
        self.ok("tick", env=F)
        path.write_text(path.read_text().replace("status: draft", "status: ready"))
        self.commit("ready")
        self.land(30)
        self.ok("tick", env=F)
        self.assertEqual(self.launched_ids(), [30])

    def test_nit_hard_stop_stops_a_session_still_answering_after_its_landing(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        self.land(30)
        self.ok("tick", env=F)  # landed, cleanup deferred
        self.ok("stop", "--hard", env=F)
        self.assertEqual([o["session"] for o in self.ops("stop")], [sess])


class ReviewRound2(PoolCase):
    """Review round 2: a hard stop that comes in while a tick is in the middle of a step."""

    def tick_here(self, *patches):
        """A tick in this process, so a step can be slowed down by a stop that comes in."""
        cwd = os.getcwd()
        with mock.patch.dict(os.environ, clean_env(self.ops_env(F)), clear=True):
            os.chdir(str(self.root))
            try:
                ctx = pa_wave.Ctx(self.root)
                for patch in patches:
                    patch.start()
                try:  # its output stays here: a runner's last line must be its result
                    with contextlib.redirect_stdout(io.StringIO()):
                        return pa_wave.tick(ctx, pa_wave.launcher(ctx), dry=False)
                finally:
                    for patch in patches:
                        patch.stop()
            finally:
                os.chdir(cwd)

    def test_r8_a_hard_stop_during_a_slow_red_check_relaunches_nothing(self):
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        self.set_fake_state({sess: "idle"})

        def slow_red(*args):  # the owner's stop comes in while the checks run
            self.ok("stop", "--hard", env=F)
            return True
        self.assertEqual(self.tick_here(mock.patch.object(pa_wave, "checks_red", slow_red)), 0)
        self.assertEqual(self.events("relaunched"), [])
        self.assertEqual(len(self.spawns()), 1)
        self.assertEqual([e["reason"] for e in self.events("needs_human")], ["hard stop"])

    def test_r8_a_hard_stop_during_a_slow_worktree_setup_launches_nothing(self):
        self.config["worktree"]["setup"] = "cd %s && %s %s stop --hard" % (
            self.root, sys.executable, SCRIPT)
        self.write_config()
        self.add_prd(31, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        self.assertTrue(self.events("pool_stopped")[0]["hard"])
        self.assertEqual(self.launched_ids(), [])
        self.assertEqual(self.spawns(), [])
        self.assertFalse((self.root / ".claude/worktrees/031").exists())
        self.assertIsNone(self.control())

    def test_r8_a_session_started_across_a_hard_stop_is_stopped_and_left_to_the_owner(self):
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, slug="next", touch="[src/b.py]")
        self.commit()
        self.state.mkdir(parents=True)
        (self.state / "control").write_text("thr_ctl\n")
        self.journal(0, "pool_started", ids=[30, 31], flight=[], control="thr_ctl")
        spawn = pa_wave.FakeLauncher.spawn

        def spawn_then_stop(launcher, spec):  # the stop comes in while the session starts
            session = spawn(launcher, spec)
            self.ok("stop", "--hard", env=F)
            return session
        self.assertEqual(self.tick_here(
            mock.patch.object(pa_wave.FakeLauncher, "spawn", spawn_then_stop)), 0)
        self.assertEqual(self.launched_ids(), [30])
        sess = self.spawns()[0]["session"]
        self.assertEqual([o["session"] for o in self.ops("stop")], [sess])
        self.assertEqual([(e["prd"], e["reason"]) for e in self.events("needs_human")],
                         [(30, "hard stop")])
        self.assertTrue((self.root / ".claude/worktrees/030").exists())  # left to the owner


    def test_hard_stop_journals_before_it_reads_the_flight(self):
        """PRD-059: a tick that spawns right after the stop read the journal is stopped too."""
        self.add_prd(30, touch="[src/a.py]")
        self.add_prd(31, slug="next", touch="[src/b.py]", needs="[30]")
        self.commit()
        self.ok("start", env=F)
        first = self.events("launched")[0]
        real, fired = pa_wave.read_events, []

        def racing(ctx):  # a tick right after this read spawns 31 unless the stop is journalled
            events = real(ctx)
            if not fired:
                fired.append(True)
                if not pa_wave.hard_stopped(real(ctx)):
                    ev = {k: v for k, v in first.items() if k not in ("ts", "prd", "event")}
                    ev.update(session="race-031", branch="prd/031-next",
                              worktree=str(self.root / ".claude/worktrees/031"))
                    pa_wave.append_event(ctx, 31, "launched", **ev)
            return events
        cwd = os.getcwd()
        with mock.patch.dict(os.environ, clean_env(self.ops_env(F)), clear=True):
            os.chdir(str(self.root))
            try:
                ctx = pa_wave.Ctx(self.root)
                with mock.patch.object(pa_wave, "read_events", racing), \
                        contextlib.redirect_stdout(io.StringIO()):
                    pa_wave.cmd_stop(ctx, argparse.Namespace(hard=True))
            finally:
                os.chdir(cwd)
        self.assertTrue(fired)
        self.assertEqual(self.launched_ids(), [30])  # the tick saw the journalled stop
        self.assertEqual([o["session"] for o in self.ops("stop")], [first["session"]])
        self.assertNotIn("stopped", self.events("pool_stopped")[-1])

    def test_the_pool_stays_while_a_cleanup_is_due(self):
        """PRD-059 Q3 (owner, 2026-12-23): a PRD that landed while its session ran keeps the
        pool and its schedule alive until its worktree and branch are cleaned up."""
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("start", env=F)
        sess = self.spawns()[0]["session"]
        self.land(30)
        self.ok("tick", env=F)  # landed while running: cleanup deferred
        self.assertEqual(self.events("cleaned"), [])
        self.assertEqual(self.events("pool_done"), [])
        self.assertTrue(self.sched())
        self.assertEqual(self.control(), "thr_ctl")
        self.ok("tick", env=F)  # still running: still due, still open
        self.assertEqual(self.events("pool_done"), [])
        for out in (self.ok("status", env=F), self.ok("brief", env=F)):  # never silent
            self.assertIn("030", out)
            self.assertIn("session ends", out)
        self.set_fake_state({sess: "idle"})
        self.ok("tick", env=F)
        self.assertEqual(len(self.events("cleaned")), 1)
        self.assertFalse((self.root / ".claude/worktrees/030").exists())
        self.assertEqual(self.git("branch", "--list", "prd/030-task").strip(), "")
        self.assertEqual(len(self.events("pool_done")), 1)
        self.assertFalse(self.sched())

class Launchers(unittest.TestCase):
    """tell and stop of the bb and cli launchers."""

    def ctx(self, tmp):
        ctx = mock.Mock()
        ctx.state = Path(tmp)
        ctx.main = Path(tmp)
        ctx.path = lambda *parts: Path(tmp).joinpath(*parts)
        return ctx

    def test_bb_tell_and_stop_call_the_thread_commands(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            runner = pa_wave.BbLauncher(self.ctx(tmp))
            calls = []
            runner.call = lambda *a: calls.append(list(a)) or (0, "", "")
            runner.tell("thr_ctl", "pool done")
            runner.stop("thr_030")
        self.assertEqual(calls, [["thread", "tell", "thr_ctl", "pool done"],
                                 ["thread", "stop", "thr_030"]])

    def test_cli_tell_appends_to_the_pool_inbox(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            runner = pa_wave.CliLauncher(self.ctx(tmp))
            with mock.patch("sys.stdout"):
                runner.tell("cli-owner", "pool done: 030")
                runner.tell("cli-owner", "second")
            text = (Path(tmp) / "inbox" / "pool.md").read_text()
        self.assertIn("pool done: 030", text)
        self.assertIn("second", text)


if __name__ == "__main__":
    unittest.main()
