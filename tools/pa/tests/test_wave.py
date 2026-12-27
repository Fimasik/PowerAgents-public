"""Contract tests for tools/pa/wave.py (fake launcher, temporary git repos)."""
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "wave.py"

CHECKS = '```json\n{"checks": [{"id": "AC1", "ac": "x", "cmd": "true"}]}\n```\n'


def clean_env(extra=None):
    """No git hook, launcher or bb variables leak in from the calling session."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("GIT_", "PA_", "BB_"))}
    env["PA_FREE_GB"] = "100"
    if extra:
        env.update(extra)
    return env


def prd_text(num, status="ready", needs="[]", touch="[src/a.py]", model=None,
             effort=None, closure=None):
    lines = ["---", "id: PRD-%03d" % num, "status: %s" % status, "class: M",
             "type: tooling", "risk: low", "needs: %s" % needs, "fixes: []",
             "touch: %s" % touch]
    if model:
        lines.append("model: %s" % model)
    if effort:
        lines.append("effort: %s" % effort)
    lines += ["created: 2026-12-08", "---", "", "# PRD %d" % num, "", "## Checks", CHECKS]
    if closure:
        lines += ["## Closure", closure, "", "## Questions for the owner",
                  "- Q%d? default: yes" % num, ""]
    return "\n".join(lines) + "\n"


CONFIG = {
    "prd_dir": "product/prd",
    "landing": {"mode": "ff", "target": "main"},
    "launcher": "fake",
    "max_running": 3,
    "min_free_gb": 15,
    "models": {"sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5"},
    "shared_paths": ["CLAUDE.md", "README.md"],
    "worktree": {"dir": ".claude/worktrees", "copy": ["local.env"]},
    "cleanup": {"commands": []},
    "permission_mode": "auto",
    "executor_rules": "rules.md",
}


class WaveCase(unittest.TestCase):
    # Suites written before pools (PRD-056) tick inside one: before each tick every PRD whose
    # file says ready joins the owner's pool, so a PRD made ready between ticks still launches.
    auto_pool = True

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve() / "repo"
        self.root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.git("config", "core.hooksPath", "/dev/null")
        (self.root / ".gitignore").write_text(".claude/worktrees/\nlocal.env\n")
        (self.root / "local.env").write_text("SECRET=1\n")
        (self.root / "rules.md").write_text("rules\n")
        (self.root / "product/prd").mkdir(parents=True)
        self.config = json.loads(json.dumps(CONFIG))
        self.write_config()
        self.state = self.root / ".git" / "pa-waves"

    def tearDown(self):
        self.git("worktree", "prune", check=False)
        self.tmp.cleanup()

    # helpers
    def git(self, *args, cwd=None, check=True):
        proc = subprocess.run(["git"] + list(args), cwd=str(cwd or self.root),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True, env=clean_env())
        if check and proc.returncode != 0:
            raise AssertionError("git %s: %s" % (" ".join(args), proc.stdout))
        return proc.stdout

    def write_config(self):
        d = self.root / ".poweragents"
        d.mkdir(exist_ok=True)
        (d / "config.json").write_text(json.dumps(self.config, indent=1))

    def add_prd(self, num, slug="task", **kw):
        (self.root / "product/prd" / ("%03d_%s.md" % (num, slug))).write_text(prd_text(num, **kw))

    def commit(self, msg="prds"):
        self.git("add", ".")
        self.git("commit", "-q", "-m", msg)

    def wave(self, *args, env=None):
        return subprocess.run([sys.executable, str(SCRIPT)] + list(args), cwd=str(self.root),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True, env=clean_env(self.pool_env(args, env)))

    def pool_env(self, args, env):
        """The environment of a wave.py call; a tick of an auto_pool suite runs in a pool."""
        if not (self.auto_pool and args and args[0] in ("tick", "relaunch")) \
                or "--dry-run" in args:
            return env  # a dry run is what the owner reads before a start
        env = dict(env or {})
        env.setdefault("PA_SCHEDULE_ADAPTER", "fake")  # a pool's end never meets a real one
        if args[0] == "relaunch":  # the owner's relaunch, from the control thread
            env.setdefault("BB_THREAD_ID", "thr_test")
            return env
        self.start_pool()
        return env

    def start_pool(self):
        """What `wave.py start` leaves behind, without its schedule and tick: a control thread
        and a pool event for the ready PRDs that are not members yet."""
        ready = []
        for path in sorted((self.root / self.config["prd_dir"]).glob("*.md")):
            m = re.match(r"([0-9]+)_", path.name)
            if m and re.search(r"^status: (ready|building)\s*$", path.read_text(), re.M):
                ready.append(int(m.group(1)))
        members, path = set(), self.state / "events.jsonl"
        for line in path.read_text().splitlines() if path.exists() else []:
            try:
                ev = json.loads(line)
            except ValueError:
                continue  # a corrupt line is the controller's to report
            if ev["event"] == "pool_started":
                members.update(ev.get("ids") or [])
            elif ev["event"] == "pool_done" or (ev["event"] == "pool_stopped"
                                                 and ev.get("hard")):
                members = set()
        new = [n for n in ready if n not in members]
        if not new:
            return
        self.state.mkdir(parents=True, exist_ok=True)
        control = self.state / "control"
        if not control.exists():
            control.write_text("thr_test\n")
        with open(str(self.state / "events.jsonl"), "a") as fh:
            fh.write(json.dumps({"ts": datetime.datetime.now().isoformat(timespec="seconds"),
                                 "prd": 0, "event": "pool_started", "ids": new,
                                 "flight": [], "control": "fixture"}) + "\n")

    def events(self, kind=None):
        path = self.state / "events.jsonl"
        if not path.exists():
            return []
        out = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
        return [e for e in out if kind is None or e["event"] == kind]

    def launched_ids(self):
        return sorted(e["prd"] for e in self.events("launched"))

    def spawns(self):
        path = self.state / "fake.jsonl"
        if not path.exists():
            return []
        calls = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
        return [c for c in calls if c["op"] == "spawn"]

    def set_fake_state(self, mapping):
        self.state.mkdir(parents=True, exist_ok=True)
        (self.state / "fake-state.json").write_text(json.dumps(mapping))

    def land(self, num, slug="task", shipped=True):
        """Do what an executor does: tagged commit in its worktree, ff-merge into main."""
        wt = self.root / ".claude/worktrees" / ("%03d" % num)
        prd = wt / "product/prd" / ("%03d_%s.md" % (num, slug))
        text = prd.read_text()
        if shipped:
            text = text.replace("status: ready", "status: shipped")
        text += "\n## Closure\n- done: all green\n\n## Questions for the owner\n- Keep it? default: yes\n"
        prd.write_text(text)
        self.git("add", str(prd), cwd=wt)
        self.git("commit", "-q", "-m", "docs(prd): close (PRD-%03d)" % num, cwd=wt)
        branch = "prd/%03d-%s" % (num, slug)
        if self.git("merge", "-q", "--ff-only", branch, check=False).strip():
            self.git("rebase", "-q", "main", cwd=wt)  # main moved: rebase, as an executor does
            self.git("merge", "-q", "--ff-only", branch)


class Eligibility(WaveCase):
    def test_ready_without_needs_launches(self):
        self.add_prd(30)
        self.commit()
        r = self.wave("tick")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.launched_ids(), [30])

    def test_unmet_needs_blocks(self):
        self.add_prd(29, slug="dep", status="ready", touch="[x/]")
        self.add_prd(30, needs="[29]")
        self.commit()
        self.wave("tick")
        self.assertNotIn(30, self.launched_ids())
        self.assertIn("blocked: needs 29", self.wave("status").stdout)

    def test_shipped_needs_unblocks(self):
        self.add_prd(29, slug="dep", status="shipped", touch="[x/]")
        self.add_prd(30, needs="[29]")
        self.commit()
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [30])

    def test_overlapping_touch_blocks(self):
        self.add_prd(30, touch="[src/a.py, docs/x.md]")
        self.add_prd(31, slug="other", touch="[docs/x.md]")
        self.commit()
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [30])
        self.assertIn("blocked: touch 30", self.wave("status").stdout)

    def test_directory_prefix_touch_blocks(self):
        self.add_prd(30, touch="[src/]")
        self.add_prd(31, slug="other", touch="[src/deep/b.py]")
        self.commit()
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [30])

    def test_shared_path_overlap_does_not_block(self):
        self.add_prd(30, touch="[src/a.py, README.md]")
        self.add_prd(31, slug="other", touch="[src/b.py, README.md]")
        self.commit()
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [30, 31])

    def test_held_blocks_and_release_unblocks(self):
        self.add_prd(30)
        self.commit()
        self.assertEqual(self.wave("hold", "30").returncode, 0)
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [])
        self.assertIn("held", self.wave("status").stdout)
        self.wave("release", "30")
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [30])

    def test_max_running_caps_launches_in_one_tick(self):
        self.config["max_running"] = 2
        self.write_config()
        for n in (30, 31, 32):
            self.add_prd(n, slug="t%d" % n, touch="[p%d/]" % n)
        self.commit()
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [30, 31])

    def test_legacy_prd_below_025_never_launches(self):
        self.config["legacy_below"] = 25  # config key; the default 0 launches every id
        self.write_config()
        self.add_prd(8, slug="old", touch="[old/]")
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [30])

    def test_low_free_disk_blocks(self):
        self.add_prd(30)
        self.commit()
        r = self.wave("tick", env={"PA_FREE_GB": "3"})
        self.assertEqual(self.launched_ids(), [])
        self.assertIn("disk", r.stdout + r.stderr)


class Launch(WaveCase):
    def test_worktree_and_branch_created(self):
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        wt = self.root / ".claude/worktrees/030"
        self.assertTrue((wt / "product/prd/030_task.md").exists())
        self.assertIn("prd/030-task", self.git("branch", "--list", "prd/*"))
        self.assertEqual(self.events("launched")[0]["branch"], "prd/030-task")

    def test_copy_paths_copied(self):
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        self.assertEqual((self.root / ".claude/worktrees/030/local.env").read_text(), "SECRET=1\n")

    def test_prompt_rendered_with_prd_path(self):
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        prompt = (self.state / "prompts/030.md").read_text()
        self.assertIn("product/prd/030_task.md", prompt)
        self.assertIn("rules.md", prompt)
        self.assertNotIn("{prd_path}", prompt)
        self.assertEqual(self.spawns()[0]["prompt_file"], str(self.state / "prompts/030.md"))

    def test_launched_event_carries_frontmatter_model_and_effort(self):
        self.add_prd(30, model="opus", effort="high")
        self.commit()
        self.wave("tick")
        ev = self.events("launched")[0]
        self.assertEqual((ev["model"], ev["effort"]), ("opus", "high"))
        self.assertEqual(ev["session"], self.spawns()[0]["session"])

    def test_launcher_gets_mapped_id_and_unknown_name_unchanged(self):
        self.add_prd(30, model="opus", touch="[a/]")
        self.add_prd(31, slug="other", model="mystery-model", touch="[b/]")
        self.commit()
        self.wave("tick")
        models = sorted(c["model"] for c in self.spawns())
        self.assertEqual(models, ["claude-opus-5-5", "mystery-model"])


class Landing(WaveCase):
    def test_tagged_commit_and_shipped_lands(self):
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        self.land(30)
        self.set_fake_state({self.events("launched")[0]["session"]: "idle"})
        r = self.wave("tick")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([e["prd"] for e in self.events("landed")], [30])
        self.assertEqual([e["prd"] for e in self.events("cleaned")], [30])
        self.assertEqual(self.events("stalled"), [])
        inbox = (self.state / "inbox/030.md").read_text()
        self.assertIn("all green", inbox)
        self.assertFalse((self.root / ".claude/worktrees/030").exists())
        self.assertNotIn("prd/030-task", self.git("branch", "--list", "prd/*"))
        self.assertIn("Keep it?", self.wave("questions").stdout)
        self.assertIn("shipped", self.wave("status").stdout)

    def test_tagged_commit_without_shipped_is_not_landed(self):
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        self.land(30, shipped=False)
        self.wave("tick")
        self.assertEqual(self.events("landed"), [])
        self.assertTrue((self.root / ".claude/worktrees/030").exists())


class Stall(WaveCase):
    def test_idle_without_landing_stalls_once(self):
        self.add_prd(30)
        self.commit()
        self.wave("tick")
        self.set_fake_state({self.events("launched")[0]["session"]: "idle"})
        self.wave("tick")
        self.wave("tick")
        self.assertEqual([e["prd"] for e in self.events("stalled")], [30])
        self.assertIn("STALLED", self.wave("status").stdout)
        self.assertEqual(len(self.spawns()), 1)


class Safety(WaveCase):
    def test_second_concurrent_tick_does_not_act(self):
        self.add_prd(30)
        self.commit()
        (self.state / "lock").mkdir(parents=True)
        r = self.wave("tick")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.launched_ids(), [])
        self.assertTrue((self.state / "lock").is_dir())

    def test_dry_run_changes_nothing(self):
        self.add_prd(30)
        self.commit()
        r = self.wave("tick", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("030", r.stdout)
        self.assertFalse((self.state / "events.jsonl").exists())
        self.assertFalse((self.root / ".claude/worktrees/030").exists())
        self.assertEqual(self.spawns(), [])

    def test_corrupt_event_line_is_skipped_with_warning(self):
        self.add_prd(30)
        self.commit()
        self.state.mkdir(parents=True)
        (self.state / "events.jsonl").write_text(
            '{not json\n{"ts": "x", "prd": 30, "event": "held", "reason": "t"}\n')
        r = self.wave("tick")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("corrupt", r.stderr)
        self.assertEqual(self.wave("events").returncode, 0)
        self.assertIn("held", self.wave("status").stdout)

    def test_tick_without_config_exits_2(self):
        (self.root / ".poweragents/config.json").unlink()
        r = self.wave("tick")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(len(r.stderr.strip().splitlines()), 1)

    def test_stale_lock_is_taken_over(self):
        self.add_prd(30)
        self.commit()
        lock = self.state / "lock"
        lock.mkdir(parents=True)
        old = time.time() - 11 * 60
        os.utime(str(lock), (old, old))
        self.wave("tick")
        self.assertEqual(self.launched_ids(), [30])
        self.assertFalse(lock.exists())


STUB_BB = '''#!%s
import json, os, sys
a = sys.argv[1:]
with open(os.environ["STUB_LOG"], "a") as fh:
    fh.write(json.dumps(a) + "\\n")
if a[:2] == ["thread", "spawn"]:
    title = a[a.index("--title") + 1]
    print(json.dumps({"id": "thr_" + title.split()[0][4:], "status": "active"}))
    print("trailing note")
elif a[:2] == ["thread", "show"]:
    replies = json.load(open(os.environ["STUB_SHOW"]))
    if a[2] not in replies:
        sys.stderr.write("Error: HTTP 404: Thread not found\\n")
        print(json.dumps({"ok": False, "error": {"code": "thread_not_found"}}))
        sys.exit(1)
    print(replies[a[2]])
'''


class BbAdapter(WaveCase):
    def setUp(self):
        super(BbAdapter, self).setUp()
        self.config["launcher"] = "bb"
        self.write_config()
        tools = Path(self.tmp.name) / "stub"
        tools.mkdir()
        self.stub = tools / "bb"
        self.stub.write_text(STUB_BB % sys.executable)
        self.stub.chmod(0o755)
        self.log = tools / "log.jsonl"
        self.show = tools / "show.json"
        self.show.write_text("{}")
        self.env = {"BB_CLI": str(self.stub), "STUB_LOG": str(self.log),
                    "STUB_SHOW": str(self.show)}

    def calls(self, sub):
        if not self.log.exists():
            return []
        rows = [json.loads(l) for l in self.log.read_text().splitlines()]
        return [r for r in rows if r[:2] == ["thread", sub]]

    def test_bb_spawn_argv_and_session_id(self):
        self.add_prd(30, model="opus", effort="high")
        self.commit()
        self.state.mkdir(parents=True)
        (self.state / "control").write_text("thr_ctl\n")
        r = self.wave("tick", env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        argv = self.calls("spawn")[0]
        opt = dict(zip(argv[2::1], argv[3::1]))
        self.assertEqual(opt["--model"], "claude-opus-5-5")
        self.assertEqual(opt["--reasoning-level"], "high")
        self.assertEqual(opt["--environment"], str(self.root / ".claude/worktrees/030"))
        self.assertEqual(opt["--parent-thread"], "thr_ctl")
        self.assertEqual(opt["--permission-mode"], "auto")
        self.assertEqual(self.events("launched")[0]["session"], "thr_030")

    def test_bb_status_mapping_and_not_found(self):
        self.config["notify"] = "none"  # every launch has a control thread now (PRD-056)
        self.write_config()
        for n in (30, 31, 32):
            self.add_prd(n, slug="t%d" % n, touch="[p%d/]" % n)
        self.commit()
        self.wave("tick", env=self.env)
        self.assertNotIn("--parent-thread", self.calls("spawn")[0])
        self.show.write_text(json.dumps({
            "thr_030": json.dumps({"thread": {"id": "thr_030", "status": "idle"}}),
            "thr_031": "garbage, not json",
        }))  # thr_032 is not found
        self.wave("tick", env=self.env)
        stalled = {e["prd"]: e["reason"] for e in self.events("stalled")}
        self.assertEqual(stalled, {30: "idle", 32: "gone"})


if __name__ == "__main__":
    unittest.main()
