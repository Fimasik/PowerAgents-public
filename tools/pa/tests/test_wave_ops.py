"""Operations contract of tools/pa/wave.py (PRD-035): brief, schedule, cli launcher.

The scheduler tools (crontab, launchctl, bb) and `claude` are stubs on PATH; HOME is a
temporary directory, so nothing of the machine's own schedule is read or written.
"""
import importlib.util
import json
import os
import plistlib
import sys
import tempfile
import time
import unittest
import warnings
from pathlib import Path
from unittest import mock

from test_wave import WaveCase, clean_env

# loaded by path: the stdlib also has a module named `wave`
_spec = importlib.util.spec_from_file_location(
    "pa_wave", str(Path(__file__).resolve().parent.parent / "wave.py"))
pa_wave = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pa_wave)

CRONTAB = """#!%s
import os, sys
path = os.environ["FAKE_CRONTAB"]
if sys.argv[1] == "-l":
    if os.environ.get("FAKE_CRONTAB_BROKEN"):
        sys.exit("crontab: permission denied")
    if not os.path.exists(path):
        sys.exit("crontab: no crontab for t")
    sys.stdout.write(open(path).read())
else:
    open(path, "w").write(sys.stdin.read())
""" % sys.executable

BB = """#!%s
import json, os, sys
path = os.environ["FAKE_BB"]
db = json.load(open(path)) if os.path.exists(path) else {"automations": [], "calls": []}
a = sys.argv[1:]
db["calls"].append(a)
if a[:2] == ["project", "list"]:
    print(json.dumps([{"id": "proj_t", "sources": [{"path": os.environ["FAKE_BB_REPO"]}]}]))
elif a[:2] == ["automation", "list"]:
    print(json.dumps(db["automations"]))
elif a[:2] == ["automation", "create"]:
    row = {"id": "auto_%%d" %% len(db["calls"]), "name": a[a.index("--name") + 1]}
    db["automations"].append(row)
    print(json.dumps(row))
elif a[:2] == ["automation", "delete"]:
    db["automations"] = [r for r in db["automations"] if r["id"] != a[2]]
json.dump(db, open(path, "w"))
""" % sys.executable

CLAUDE = """#!%s
import json, os, sys, time
with open(os.environ["STUB_LOG"], "a") as fh:
    fh.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd(),
                         "env": sorted(k for k in os.environ if k.startswith("CLAUDE"))}) + "\\n")
for _ in range(600):
    if not os.path.exists(os.environ["STUB_BLOCK"]):
        break
    time.sleep(0.05)
bad = os.path.exists(os.environ["STUB_BLOCK"] + ".error")
print(json.dumps({"type": "result", "is_error": bad,
                  "subtype": "error_during_execution" if bad else "success",
                  "result": "API Error: boom" if bad else "done"}))
""" % sys.executable


class OpsCase(WaveCase):
    auto_pool = False  # a subclass that ticks the old way sets it

    def setUp(self):
        super().setUp()
        base = Path(self.tmp.name).resolve()
        self.bin, self.home = base / "bin", base / "home"
        self.projects = base / "projects"
        for d in (self.bin, self.home, self.projects):
            d.mkdir()
        self.crontab = base / "crontab.txt"
        self.bbdb = base / "bb.json"
        self.stub_log = base / "claude.jsonl"
        self.block = base / "claude.block"
        self.stub("crontab", CRONTAB)
        self.stub("bb", BB)
        self.stub("launchctl", "#!/bin/sh\nexit 0\n")

    def tearDown(self):
        if self.block.exists():
            self.block.unlink()
        super().tearDown()

    def stub(self, name, body):
        path = self.bin / name
        path.write_text(body)
        path.chmod(0o755)

    def ops_env(self, extra=None):
        env = {"HOME": str(self.home), "PA_PROJECTS_DIR": str(self.projects),
               "PATH": "%s%s%s" % (self.bin, os.pathsep, os.environ["PATH"]),
               "FAKE_CRONTAB": str(self.crontab), "FAKE_BB": str(self.bbdb),
               "FAKE_BB_REPO": str(self.root), "STUB_LOG": str(self.stub_log),
               "STUB_BLOCK": str(self.block)}
        env.update(extra or {})
        return env

    def wave(self, *args, env=None):
        return super().wave(*args, env=self.ops_env(env))

    def ok(self, *args, env=None):
        r = self.wave(*args, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def stub_calls(self, count=1):
        deadline = time.time() + 10
        while time.time() < deadline:
            if self.stub_log.exists():
                calls = [json.loads(l) for l in self.stub_log.read_text().splitlines()]
                if len(calls) >= count:
                    return calls
            time.sleep(0.05)
        self.fail("the claude stub was not called %d time(s)" % count)


class Brief(OpsCase):
    auto_pool = True

    def mixed(self):
        """Ten PRDs: running, stalled, eligible, blocked, held, landed."""
        for num in range(30, 33):
            self.add_prd(num, slug="t%d" % num, touch="[src/p%d.py]" % num,
                         closure="- done %d and proved it" % num)
        self.commit()
        self.ok("tick")
        for num in (33, 34):
            self.add_prd(num, slug="t%d" % num, needs="[30]", touch="[src/p%d.py]" % num)
        for num in (35, 36, 37):
            self.add_prd(num, slug="t%d" % num, touch="[src/q%d.py]" % num)
        for num in (38, 39):
            self.add_prd(num, slug="t%d" % num, touch="[src/p31.py]")
        self.commit()
        self.ok("hold", "37")
        sessions = {e["prd"]: e["session"] for e in self.events("launched")}
        self.set_fake_state({sessions[31]: "idle"})
        self.ok("tick")

    def test_brief_fits_one_screen_with_ten_prds(self):
        self.mixed()
        out = self.ok("brief")
        self.assertLessEqual(len(out.splitlines()), 25, out)
        for word in ("RUNNING", "STALLED", "BLOCKED", "HELD", "spend"):
            self.assertIn(word, out)

    def test_brief_stays_at_25_lines_when_everything_overflows(self):
        self.config["max_running"] = 20
        self.write_config()
        for num in range(30, 70):
            self.add_prd(num, slug="t%d" % num, touch="[src/p%d.py]" % num)
        self.commit()
        self.ok("tick")
        out = self.ok("brief")
        self.assertLessEqual(len(out.splitlines()), 25, out)
        self.assertIn("more", out)

    def test_a_combined_line_keeps_every_id(self):
        for num in (30, 31):
            self.add_prd(num, slug="t%d" % num, touch="[src/p%d.py]" % num)
        self.commit()
        line = [l for l in self.ok("brief").splitlines() if l.startswith("NEXT")][0]
        self.assertIn("030 PRD 30", line)
        self.assertIn("031 PRD 31", line)

    def test_brief_new_prints_nothing_the_second_time(self):
        self.mixed()
        self.assertIn("RUNNING", self.ok("brief", "--new"))
        self.assertEqual(self.ok("brief", "--new"), "")

    def test_brief_new_prints_a_landing_in_between(self):
        self.add_prd(30, closure="- wired the thing; 3 checks green")
        self.commit()
        self.ok("tick")
        self.assertIn("Q30?", self.ok("brief", "--new"))
        self.land(30)
        self.set_fake_state({self.events("launched")[0]["session"]: "idle"})
        self.ok("tick")
        self.ok("inbox", "--new")  # reading the inbox does not hide the landing from --new
        out = self.ok("brief", "--new")
        self.assertIn("LANDED", out)
        self.assertIn("wired the thing", out)
        self.assertNotIn("Q30?", out)  # shown while it ran, not news again


class Cron(OpsCase):
    auto_pool = True

    ENV = {"PA_SCHEDULE_ADAPTER": "cron"}
    OTHER = "0 4 * * * /usr/local/bin/backup\n"

    def tagged(self):
        return [l for l in self.crontab.read_text().splitlines() if "# pa-wave:" in l]

    def test_install_writes_one_tagged_line(self):
        self.crontab.write_text(self.OTHER)
        self.ok("schedule", "install", env=self.ENV)
        self.assertEqual(len(self.tagged()), 1)
        self.assertTrue(self.tagged()[0].startswith("*/2 * * * * "))
        self.assertIn(self.OTHER, self.crontab.read_text())
        script = (self.state / "schedule" / "tick.sh").read_text()
        self.assertIn("wave.py", script)
        self.assertIn(" tick", script)

    def test_installing_twice_leaves_one_line_and_rounds_up(self):
        self.ok("schedule", "install", env=self.ENV)
        self.ok("schedule", "install", "--every", "150", env=self.ENV)
        self.assertEqual(len(self.tagged()), 1)
        self.assertTrue(self.tagged()[0].startswith("*/3 "))

    def test_remove_deletes_only_the_tagged_line(self):
        neighbour = "*/2 * * * * x # pa-wave:%s2\n" % self.root
        self.crontab.write_text(self.OTHER + neighbour)
        self.ok("schedule", "install", env=self.ENV)
        self.ok("schedule", "remove", env=self.ENV)
        self.assertEqual(self.crontab.read_text(), self.OTHER + neighbour)

    def test_an_unreadable_crontab_is_never_overwritten(self):
        self.crontab.write_text(self.OTHER)
        r = self.wave("schedule", "install",
                      env=dict(self.ENV, FAKE_CRONTAB_BROKEN="1"))
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.crontab.read_text(), self.OTHER)

    def test_status_names_the_adapter_and_the_last_tick(self):
        out = self.ok("schedule", "status", env=self.ENV)
        self.assertIn("not installed", out)
        self.assertIn("never", out)
        self.ok("schedule", "install", env=self.ENV)
        self.ok("tick")
        out = self.ok("schedule", "status", env=self.ENV)
        self.assertIn("cron", out)
        self.assertNotIn("never", out)


class Launchd(OpsCase):
    ENV = {"PA_SCHEDULE_ADAPTER": "launchd"}

    def test_install_writes_a_valid_plist_with_the_interval(self):
        self.ok("schedule", "install", "--every", "90", env=self.ENV)
        plists = list((self.home / "Library/LaunchAgents").glob("*.plist"))
        self.assertEqual(len(plists), 1)
        self.assertIn(self.root.name, plists[0].name)
        with open(str(plists[0]), "rb") as fh:
            data = plistlib.load(fh)
        self.assertEqual(data["StartInterval"], 90)
        self.assertEqual(data["WorkingDirectory"], str(self.root))
        self.assertIn("launchd", self.ok("schedule", "status", env=self.ENV))
        self.ok("schedule", "remove", env=self.ENV)
        self.assertEqual(list((self.home / "Library/LaunchAgents").glob("*.plist")), [])


class BbAutomation(OpsCase):
    ENV = {"PA_SCHEDULE_ADAPTER": "bb"}

    def test_install_twice_replaces_the_automation(self):
        self.ok("schedule", "install", env=self.ENV)
        self.ok("schedule", "install", env=self.ENV)
        db = json.loads(self.bbdb.read_text())
        self.assertEqual(len(db["automations"]), 1)
        create = [c for c in db["calls"] if c[:2] == ["automation", "create"]][-1]
        flags = dict(zip(create[2::2], create[3::2]))
        self.assertEqual(flags["--project"], "proj_t")
        self.assertEqual(flags["--cron"], "*/2 * * * *")
        self.assertEqual(flags["--interpreter"], "bash")
        self.assertIn("/", flags["--timezone"] + "/")
        self.assertTrue(Path(flags["--script-file"]).is_file())
        self.ok("schedule", "remove", env=self.ENV)
        self.assertEqual(json.loads(self.bbdb.read_text())["automations"], [])


class Control(OpsCase):
    auto_pool = True

    def test_attach_says_what_it_did_and_detach_removes_the_marker(self):
        out = self.ok("attach", env={"BB_THREAD_ID": "thr_ctl"})
        self.assertEqual(len(out.splitlines()), 1)
        self.assertIn("thr_ctl", out)
        self.assertIn("thr_ctl", self.ok("status"))
        self.ok("detach")
        self.assertFalse((self.state / "control").exists())
        self.ok("detach")  # twice is not an error

    def test_notify_none_spawns_without_a_parent(self):
        self.ok("attach", env={"BB_THREAD_ID": "thr_ctl"})
        self.add_prd(30, touch="[src/a.py]")
        self.commit()
        self.ok("tick")
        self.config["notify"] = "none"
        self.write_config()
        self.add_prd(31, slug="u", touch="[src/b.py]")
        self.commit()
        self.ok("tick")
        parents = {c["prd"]: c["parent"] for c in self.spawns()}
        self.assertEqual(parents, {30: "thr_ctl", 31: ""})


class CliLauncher(OpsCase):
    auto_pool = True

    def setUp(self):
        super().setUp()
        warnings.simplefilter("ignore", ResourceWarning)  # detached processes, on purpose
        self.stub("claude", CLAUDE)
        self.config["launcher"] = "cli"
        self.config["budget"] = {"window_usd": 100, "per_prd_usd": 7}
        self.write_config()
        self.add_prd(30)
        self.commit()

    def launcher(self, **env):
        """The launcher in this process, under the same environment as the script gets."""
        patch = mock.patch.dict(os.environ, clean_env(self.ops_env(env)), clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        return pa_wave.launcher(pa_wave.Ctx(self.root))

    def spec(self):
        prompt = Path(self.tmp.name) / "prompt.md"
        prompt.write_text("Execute PRD-030\n")
        return {"prd": 30, "worktree": str(self.root), "prompt_file": str(prompt),
                "model": "claude-sonnet-5-5", "effort": "high", "permission_mode": "auto"}

    def wait_for(self, runner, session, want):
        deadline = time.time() + 10
        while time.time() < deadline:
            if runner.state(session) == want:
                return
            time.sleep(0.05)
        self.fail("state is %s, not %s" % (runner.state(session), want))

    def test_spawn_builds_the_command_line(self):
        runner = self.launcher(CLAUDECODE="1", CLAUDE_CODE_ENTRYPOINT="cli")
        session = runner.spawn(self.spec())
        call = self.stub_calls()[0]
        self.assertEqual(call["argv"], [
            "-p", "Execute PRD-030\n", "--model", "claude-sonnet-5-5", "--effort", "high",
            "--permission-mode", "auto", "--session-id", session,
            "--output-format", "json", "--max-budget-usd", "7"])
        self.assertEqual(call["cwd"], str(self.root))
        self.assertNotIn("CLAUDECODE", call["env"])
        self.assertNotIn("CLAUDE_CODE_ENTRYPOINT", call["env"])
        self.assertTrue((self.state / "cli" / ("%s.pid" % session)).is_file())

    def test_state_follows_the_pid_and_the_result_file(self):
        self.block.write_text("")
        runner = self.launcher()
        session = runner.spawn(self.spec())
        self.stub_calls()
        self.assertEqual(runner.state(session), "running")
        self.block.unlink()
        self.wait_for(runner, session, "idle")
        Path(str(self.block) + ".error").write_text("")
        failed = runner.spawn(self.spec())
        self.wait_for(runner, failed, "failed")
        self.assertIn("boom", runner.reason(failed))
        self.assertEqual(runner.state("no-such-session"), "gone")

    def test_resume_passes_the_session_id(self):
        runner = self.launcher()
        session = runner.spawn(self.spec())
        self.wait_for(runner, session, "idle")
        runner.resume(session, "go on")
        argv = self.stub_calls(2)[1]["argv"]
        self.assertEqual(argv[:4], ["-p", "go on", "--resume", session])
        self.assertIn("--permission-mode", argv)
        self.assertNotIn("--session-id", argv)

    def test_a_missing_claude_binary_is_failed_with_one_line_reason(self):
        (self.bin / "claude").unlink()
        runner = self.launcher(PATH="%s:/usr/bin:/bin" % self.bin)
        session = runner.spawn(self.spec())
        self.assertEqual(runner.state(session), "failed")
        self.assertEqual(runner.reason(session), "claude is not on PATH")
        with self.assertRaises(pa_wave.WaveError):
            runner.resume(session, "go on")

    def test_tick_launches_and_reports_the_failure(self):
        Path(str(self.block) + ".error").write_text("")
        self.ok("tick")
        session = self.events("launched")[0]["session"]
        self.stub_calls()
        runner = self.launcher()
        self.wait_for(runner, session, "failed")
        self.ok("tick")
        self.assertIn("boom", self.events("stalled")[0]["reason"])
        self.assertIn("boom", self.ok("brief"))


class ControllerCleanup(OpsCase):
    def test_controller_cleanup_waits_for_the_session_then_keeps_artifacts(self):
        F = {"PA_SCHEDULE_ADAPTER": "fake", "BB_THREAD_ID": "thr_ctl"}
        (self.root / ".gitignore").write_text(
            ".claude/worktrees/\nlocal.env\nbuild/\nproduct/review/\n")
        self.config["cleanup"] = {"commands": [], "build_paths": ["build"]}
        self.write_config()
        self.add_prd(30)
        self.commit()
        self.ok("start", env=F)
        wt = self.root / ".claude/worktrees/030"
        (wt / "build").mkdir()
        (wt / "build/a.o").write_text("o")
        (wt / "product/review").mkdir(parents=True)
        (wt / "product/review/new.md").write_text("from worktree")
        (wt / "product/review/same.md").write_text("from worktree")
        (self.root / "product/review").mkdir(parents=True)
        (self.root / "product/review/same.md").write_text("main copy")
        self.land(30)
        self.ok("tick", env=F)
        self.assertTrue(wt.exists(), "cleanup ran while the session was running")
        self.set_fake_state({self.spawns()[0]["session"]: "idle"})
        self.ok("tick", env=F)
        self.assertFalse(wt.exists())
        self.assertEqual(self.git("branch", "--list", "prd/030-task").strip(), "")
        review = self.root / "product/review"
        self.assertEqual((review / "new.md").read_text(), "from worktree")
        self.assertEqual((review / "same.md").read_text(), "main copy")
        self.assertEqual((review / "same.PRD-030.md").read_text(), "from worktree")


if __name__ == "__main__":
    unittest.main()
