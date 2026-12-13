"""Trace modes contract (PRD-044): init, the wave controller, prd.py and forge.py under
`trace: local | visible` and `public: true`. Temporary repositories; the fake launcher and
the fake forge of test_wave / test_wave_landing."""
import importlib.util
import json
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path

from test_init import InitCase, git as init_git, snapshot
from test_wave import clean_env
from test_wave_landing import LandingCase, PrCase

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
TRACE = TOOLS / "trace.py"
PRD = TOOLS / "prd.py"
BEGIN = "# PowerAgents trace=local begin"
END = "# PowerAgents trace=local end"
LOCAL_ENTRIES = ["/.poweragents/", "/tools/pa/", "/tools/pa-project/", "/product/prd/",
                 "/product/", "/CLAUDE.local.md", "/.claude/settings.local.json",
                 "/.claude/worktrees/", "/.claude/rules/poweragents.md"]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def block(text):
    """The lines of the trace=local block of an exclude file, or None."""
    lines = text.splitlines()
    if BEGIN not in lines:
        return None
    return lines[lines.index(BEGIN) + 1:lines.index(END)]


# ---------------------------------------------------------------- init

class TestInitModes(InitCase):
    def exclude(self, proj):
        path = proj / ".git" / "info" / "exclude"
        return path.read_text() if path.exists() else ""

    def answers(self, data):
        path = self.tmp / ("answers-%d.json" % time.time_ns())
        path.write_text(json.dumps(data))
        return path

    def status(self, proj):
        return init_git(proj, "status", "--porcelain", "--untracked-files=all").stdout.strip()

    def test_new_project_local_is_invisible(self):
        proj, src = self.make_project("empty"), self.make_source()
        self.apply(proj, src)
        cfg = self.config(proj)
        self.assertEqual((cfg["trace"], cfg["public"]), ("local", False))
        self.assertEqual(cfg["legacy_below"], 0)  # R2-9
        self.assertEqual(sorted(block(self.exclude(proj)) or []), sorted(LOCAL_ENTRIES))
        self.assertFalse((proj / ".gitignore").exists())
        self.assertTrue((proj / "tools/pa/wave.py").is_file())
        self.assertEqual(self.status(proj), "")
        self.assertEqual(self.detect(proj)["claude_section_file"], "CLAUDE.local.md")

    def test_second_apply_changes_nothing(self):
        proj, src = self.make_project("empty"), self.make_source()
        self.apply(proj, src)
        before, exclude = snapshot(proj), self.exclude(proj)
        res = self.apply(proj, src)
        self.assertIn("nothing changed", res.stdout)
        self.assertEqual(snapshot(proj), before)
        self.assertEqual(self.exclude(proj), exclude)

    def test_tracked_path_is_not_excluded_and_reported(self):
        proj, src = self.make_project("empty"), self.make_source()
        (proj / "product").mkdir()
        (proj / "product/README.md").write_text("# product notes\n")
        init_git(proj, "add", "product/README.md")
        init_git(proj, "commit", "-qm", "product")
        res = self.apply(proj, src)
        entries = block(self.exclude(proj))
        self.assertNotIn("/product/", entries)
        self.assertIn("/product/prd/", entries)
        self.assertRegex(res.stdout, r"kept tracked.*product/")
        self.assertEqual(self.status(proj), "")

    def test_existing_project_stays_visible(self):
        proj, src = self.make_project("empty"), self.make_source()
        (proj / ".poweragents").mkdir()
        (proj / ".poweragents/config.json").write_text(json.dumps({"max_running": 1}))
        self.apply(proj, src)
        cfg = self.config(proj)
        self.assertEqual((cfg["trace"], cfg["public"]), ("visible", False))
        self.assertIn(".poweragents/config.local.json", (proj / ".gitignore").read_text())
        self.assertIsNone(block(self.exclude(proj)))
        self.assertEqual(self.detect(proj)["claude_section_file"], "CLAUDE.md")

    def test_answer_does_not_overwrite_an_existing_trace_key(self):
        proj, src = self.make_project("empty"), self.make_source()
        (proj / ".poweragents").mkdir()
        (proj / ".poweragents/config.json").write_text(json.dumps({"trace": "visible"}))
        self.apply(proj, src, "--answers", self.answers({"trace": "local", "public": True}))
        cfg = self.config(proj)
        self.assertEqual((cfg["trace"], cfg["public"]), ("visible", True))
        self.assertIsNone(block(self.exclude(proj)))

    def test_check_does_not_flag_missing_trace_key(self):
        proj, src = self.make_project("empty"), self.make_source()
        self.apply(proj, src, "--answers", self.answers({"trace": "visible"}))
        cfg = self.config(proj)
        del cfg["trace"], cfg["public"]
        (proj / ".poweragents/config.json").write_text(json.dumps(cfg))
        res = self.run_init("check", "--root", proj, "--source", src)
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertNotIn("trace", res.stdout)

    def test_check_in_local_mode_reports_tracked_paths_and_missing_entries(self):
        proj, src = self.make_project("empty"), self.make_source()
        self.apply(proj, src)
        path = proj / ".git/info/exclude"
        path.write_text(path.read_text().replace("/tools/pa-project/\n", ""))
        (proj / "tools/pa-project").mkdir(parents=True)
        res = self.run_init("check", "--root", proj, "--source", src)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("tools/pa-project/", res.stdout)

    def test_trace_switch_prints_untrack_commands_and_changes_nothing(self):
        proj, src = self.make_project("empty"), self.make_source()
        self.apply(proj, src, "--answers", self.answers({"trace": "visible"}))
        init_git(proj, "add", ".")
        init_git(proj, "commit", "-qm", "framework")
        tracked = init_git(proj, "ls-files").stdout
        res = self.run_init("trace", "--root", proj, "--mode", "local")
        self.assertEqual(res.returncode, 0, res.stdout)
        commands = [l.strip() for l in res.stdout.splitlines() if "git rm --cached -r" in l]
        self.assertTrue(any(".poweragents/" in c for c in commands), res.stdout)
        self.assertTrue(any("tools/pa/" in c for c in commands), res.stdout)
        self.assertIn("history", res.stdout)
        self.assertEqual(init_git(proj, "ls-files").stdout, tracked)
        changed = init_git(proj, "diff", "--name-only").stdout.split()
        self.assertLessEqual(set(changed), {".poweragents/config.json"})
        self.assertIsNotNone(block(self.exclude(proj)))
        self.assertEqual(self.config(proj)["trace"], "local")

    def test_switch_back_removes_only_own_block(self):
        proj, src = self.make_project("empty"), self.make_source()
        path = proj / ".git/info/exclude"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("*.tmp\n")
        self.apply(proj, src)
        self.assertIsNotNone(block(self.exclude(proj)))
        res = self.run_init("trace", "--root", proj, "--mode", "visible", "--public", "true")
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(self.exclude(proj).strip(), "*.tmp")
        cfg = self.config(proj)
        self.assertEqual((cfg["trace"], cfg["public"]), ("visible", True))


# ---------------------------------------------------------------- wave

class LocalMixin(object):
    """Config `trace: local` and the exclude block, written before the first commit."""
    public = False

    def make_local(self):
        self.config["trace"] = "local"
        self.config["public"] = self.public
        self.write_config()
        exclude = self.root / ".git" / "info" / "exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        exclude.write_text("%s\n%s\n%s\n" % (BEGIN, "\n".join(LOCAL_ENTRIES), END))

    def prd_path(self, num, slug="task"):
        return self.root / "product/prd" / ("%03d_%s.md" % (num, slug))

    def prd_status(self, num, slug="task"):
        return re.search(r"(?m)^status: (\w+)", self.prd_path(num, slug).read_text()).group(1)

    def work(self, num, subject, status="review", name="src/a.py"):
        """What an executor does in local mode: the PRD edited in place in the main checkout,
        the work committed in its worktree."""
        path = self.prd_path(num)
        path.write_text(re.sub(r"(?m)^status: \w+", "status: %s" % status, path.read_text()))
        wt = self.wt(num)
        (wt / name).parent.mkdir(parents=True, exist_ok=True)
        (wt / name).write_text("x = %d\n" % time.time_ns())
        self.git("add", name, cwd=wt)
        self.git("commit", "-q", "-m", subject, cwd=wt)
        self.set_states(**{self.session(num): "idle"})

    def journal(self, num=None):
        path = self.root / ".git" / "pa-trace" / "journal.jsonl"
        rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()] \
            if path.exists() else []
        return [r for r in rows if num is None or r["prd"] == num]

    def launch_local(self, num=40, **kw):
        self.put(num, **kw)
        self.tick()
        self.assertEqual(self.launched_ids(), [num])

    def land_by_controller(self, subject):
        self.launch_local()
        self.work(40, subject)
        self.tick()
        self.assertEqual(len(self.events("review_started")), 1, self.events())
        self.verdict(40, {"verdict": "PROCEED", "findings": []})
        self.tick()


class TestWaveLocalPrivate(LocalMixin, LandingCase):
    def setUp(self):
        super().setUp()
        self.make_local()
        self.commit("base")

    def test_lands_without_shipped_commit_and_prd_stays_untracked(self):
        self.land_by_controller("feat: work (PRD-040)")
        subjects = self.git("log", "--format=%s", "main").splitlines()
        self.assertEqual(subjects[0], "feat: work (PRD-040)")
        self.assertFalse([s for s in subjects if "shipped" in s], subjects)
        self.assertEqual(self.prd_status(40), "shipped")
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all").strip(), "")
        self.assertNotIn("product/prd/040_task.md",
                         self.git("ls-tree", "-r", "--name-only", "main").split())
        self.assertTrue(self.journal(40))
        self.assertIn(self.git("rev-parse", "main").strip(), [r["sha"] for r in self.journal(40)])
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])

    def test_worktree_gets_framework_copies_and_absolute_prd_path(self):
        (self.root / "tools/pa").mkdir(parents=True)
        (self.root / "tools/pa/x.py").write_text("x\n")
        (self.root / "CLAUDE.local.md").write_text("# local\n")
        self.launch_local()
        wt = self.wt(40)
        for rel in (".poweragents/config.json", "tools/pa/x.py", "CLAUDE.local.md"):
            self.assertTrue((wt / rel).is_file(), rel)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all", cwd=wt)
                         .strip(), "")
        prompt = self.spawns()[-1]["prompt"]
        self.assertIn(str(self.prd_path(40)), prompt)
        settings = json.loads((wt / ".claude/settings.local.json").read_text())
        self.assertIn("Edit(/%s)" % self.prd_path(40),
                      settings["permissions"].get("allow") or [])

    def test_claim_git_is_forced_to_none(self):
        remote = Path(self.tmp.name).resolve() / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)],
                       check=True, env=clean_env())
        self.git("remote", "add", "origin", str(remote))
        self.git("push", "-q", "origin", "main")
        self.config["claim"] = {"strategy": "git"}
        self.write_config()
        self.put(40, risk="low")
        r = self.wave("tick")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.launched_ids(), [40])
        self.assertIn("claim", r.stderr)
        self.assertEqual(self.events("claimed"), [])
        self.assertNotIn("claim", self.git("log", "--format=%s", "origin/main"))


    def test_check_safety_gate_runs_on_the_main_checkout_prd(self):
        path = self.put(40)  # the dangerous check is there at launch, so in the snapshot
        path.write_text(path.read_text().replace("test ! -f red.flag", "git push -q origin main"))
        self.tick()
        self.work(40, "feat: work (PRD-040)")
        self.tick()
        self.assertEqual(self.events("review_started"), [])
        self.assertEqual([e["prd"] for e in self.events("needs_human")], [40])
        reason = self.events("needs_human")[-1]["reason"]
        self.assertIn("safety gate", reason)
        self.assertIn(str(self.prd_path(40)), reason)


class TestWaveLocalPublic(LocalMixin, LandingCase):
    public = True

    def setUp(self):
        super().setUp()
        self.make_local()
        self.commit("base")

    def test_no_tag_in_subjects_and_landed_via_journal(self):
        self.land_by_controller("feat: work")
        subjects = self.git("log", "--format=%s", "main")
        self.assertNotIn("PRD", subjects)
        self.assertEqual(self.prd_status(40), "shipped")
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])

    def day(self):
        self.put(40, risk="low")
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")

    def day_commit(self, subject, name, prd=None):
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_text(name + "\n")
        self.git("add", name)
        self.git("commit", "-q", "-m", subject)
        sha = self.git("rev-parse", "HEAD").strip()
        if prd:
            r = subprocess.run([sys.executable, str(TRACE), "record", "--prd", str(prd),
                                "--range", "%s^..%s" % (sha, sha), "--landed"],
                               cwd=str(self.root),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               universal_newlines=True, env=clean_env())
            self.assertEqual(r.returncode, 0, r.stderr)
        return sha

    def test_promote_finds_untagged_commits_by_journal(self):
        self.day()
        self.day_commit("misc: other", "c.txt")  # first: the pick gets a new parent and sha
        self.day_commit("feat: a", "src/a.py", prd=40)
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.git("ls-tree", "-r", "--name-only", "main").split()
        self.assertIn("src/a.py", files)
        self.assertNotIn("c.txt", files)
        head = self.git("rev-parse", "main").strip()
        self.assertIn(head, [row["sha"] for row in self.journal(40) if row["src"] == "promote"])
        self.assertNotIn("PRD", self.git("log", "--format=%s", "main"))

    def test_untagged_foreign_commit_inside_range_is_still_refused(self):
        self.day()
        self.day_commit("feat: a", "src/a.py", prd=40)
        self.day_commit("wip without tag", "src/a2.py")
        self.day_commit("feat: a3", "src/a3.py", prd=40)
        before = self.git("rev-parse", "main").strip()
        r = self.wave("promote", "--prd", "40")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("wip without tag", r.stdout + r.stderr)
        self.assertEqual(self.git("rev-parse", "main").strip(), before)


class TestWaveLocalPr(LocalMixin, PrCase):
    public = True

    def setUp(self):
        LandingCase.setUp(self)
        self.make_local()
        self.remote = Path(self.tmp.name).resolve() / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)],
                       check=True, env=clean_env())
        self.git("remote", "add", "origin", str(self.remote))
        self.config["landing"]["mode"] = "pr"
        self.config["claim"] = {"strategy": ""}  # unset: git in mode pr with an origin
        self.write_config()
        self.commit("base")
        self.git("push", "-q", "origin", "main")

    def branch(self):
        return self.events("launched")[-1]["branch"]

    def open_local_pr(self):
        wt = self.wt(40)
        self.git("push", "-q", "-u", "origin", "HEAD", cwd=wt)
        r = self.forge("open-pr", "--prd", str(self.prd_path(40)), "--base", "main", cwd=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.set_pr(checks="pass")

    def test_foreign_commit_on_the_target_is_not_journalled(self):
        self.launch_local(risk="low")
        self.assertEqual(self.events("claimed") + self.events("claim_lost"), [])
        (self.root / "hotfix.txt").write_text("h\n")
        self.git("add", "hotfix.txt")
        self.git("commit", "-q", "-m", "hotfix")
        self.git("push", "-q", "origin", "main")
        hotfix = self.git("rev-parse", "HEAD").strip()
        self.work(40, "feat: work")
        wt = self.wt(40)
        self.git("fetch", "-q", "origin", cwd=wt)
        self.git("rebase", "-q", "origin/main", cwd=wt)
        self.open_local_pr()
        self.tick()
        self.git("push", "-q", "origin", "%s:main" % self.branch())
        self.tick()
        shas = [row["sha"] for row in self.journal(40)]
        self.assertIn(self.git("rev-parse", self.branch()).strip(), shas)
        self.assertNotIn(hotfix, shas)

    def test_merged_pull_request_sets_shipped_without_a_commit(self):
        self.launch_local(risk="low")
        self.work(40, "feat: work")
        wt = self.wt(40)
        self.git("push", "-q", "-u", "origin", "HEAD", cwd=wt)
        r = self.forge("open-pr", "--prd", str(self.prd_path(40)), "--base", "main", cwd=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.set_pr(checks="pass")
        pr = self.forge_db()["prs"][-1]
        self.assertEqual(pr["title"], "PRD 40")
        self.assertEqual(pr["body"], "")
        self.tick()
        self.assertEqual(len(self.ops("merge")), 1)
        self.git("push", "-q", "origin", "%s:main" % self.branch())  # what the forge merge does
        self.tick()
        self.assertEqual(self.prd_status(40), "shipped")
        self.assertIn(self.git("rev-parse", self.branch()).strip(),
                      [row["sha"] for row in self.journal(40)])
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        log = subprocess.run(["git", "--git-dir", str(self.remote), "log", "--format=%s",
                              "main"], stdout=subprocess.PIPE, universal_newlines=True,
                             env=clean_env()).stdout
        self.assertNotIn("PRD", log)


class TestWaveVisible(LandingCase):
    def setUp(self):
        super().setUp()
        self.commit("base")

    def land(self):
        self.put(40)
        self.commit()
        self.tick()
        self.to_review(40)
        self.tick()
        self.verdict(40, {"verdict": "PROCEED", "findings": []})
        self.tick()

    def journal(self, num):
        path = self.root / ".git" / "pa-trace" / "journal.jsonl"
        rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()] \
            if path.exists() else []
        return [r for r in rows if r["prd"] == num]

    def test_shipped_commit_and_tags_unchanged(self):
        self.land()
        subjects = self.git("log", "--format=%s", "main").splitlines()
        self.assertEqual(subjects[:2], ["chore: PRD-040 shipped (PRD-040)",
                                        "feat: work (PRD-040)"])
        self.assertEqual(self.main_prd_status(40), "shipped")
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])

    def test_journal_written_anyway(self):
        self.land()
        shas = [r["sha"] for r in self.journal(40)]
        self.assertIn(self.git("rev-parse", "main").strip(), shas)
        self.assertIn(self.git("rev-parse", "main~1").strip(), shas)
        self.assertEqual(set(r["src"] for r in self.journal(40)), {"controller"})


# ---------------------------------------------------------------- review round 1

class TestLocalGuards(LocalMixin, LandingCase):
    """F1 snapshot, F4 wrapper copies, F7 fix text, F14 stall_kind, F17 legacy floor."""

    def setUp(self):
        super().setUp()
        self.make_local()
        self.commit("base")

    def test_live_check_edit_needs_human_with_the_diff(self):  # F1
        self.launch_local()
        path = self.prd_path(40)
        path.write_text(path.read_text().replace("test ! -f red.flag", "true"))
        self.work(40, "feat: work (PRD-040)", name="red.flag")
        self.tick()
        self.assertEqual(self.events("review_started"), [])
        human = self.events("needs_human")
        self.assertEqual([e["prd"] for e in human], [40])
        log = (self.state / "reviews" / "040.log").read_text()
        self.assertIn("test ! -f red.flag", log)
        self.assertIn("live PRD", log)

    def test_risk_edit_needs_human(self):  # F1
        self.launch_local()
        path = self.prd_path(40)
        path.write_text(path.read_text().replace("risk: medium", "risk: low"))
        self.work(40, "feat: work (PRD-040)")
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("needs_human")], [40])

    def self_land(self):
        """The executor lands its work itself on the target and sets `shipped`."""
        path = self.prd_path(40)
        path.write_text(re.sub(r"(?m)^status: \w+", "status: shipped", path.read_text()))
        wt = self.wt(40)
        (wt / "src").mkdir(exist_ok=True)
        (wt / "src/a.py").write_text("x = %d\n" % time.time_ns())
        self.git("add", "src/a.py", cwd=wt)
        self.git("commit", "-q", "-m", "feat: work (PRD-040)", cwd=wt)
        self.git("merge", "-q", "--ff-only", self.events("launched")[-1]["branch"])
        self.set_states(**{self.session(40, "relaunched") if self.events("relaunched")
                           else self.session(40): "idle"})

    def lower_risk(self):
        path = self.prd_path(40)
        path.write_text(path.read_text().replace("risk: medium", "risk: low"))

    def test_lowered_risk_then_relaunch_never_lands(self):  # R2-2
        self.launch_local()
        self.lower_risk()
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual(len(self.events("needs_human")), 1)
        r = self.wave("relaunch", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        wave = load("pa_wave_gated", TOOLS / "wave.py")
        ctx = wave.Ctx(self.root)
        item = wave.gated_item(ctx, 40, wave.load_prds(ctx)[40])
        self.assertEqual(item["fm"]["risk"], "medium")  # routing and prompt as launched
        self.assertEqual(wave.landing_kind(ctx, item), "review")
        self.self_land()
        self.tick()
        self.tick()
        self.assertEqual(self.events("landed"), [])
        self.assertEqual(len(self.events("needs_human")), 2)
        self.assertIn("--accept-prd-changes", self.events("needs_human")[-1]["reason"])
        status = self.wave("status").stdout
        self.assertRegex(status, r"(?m)^040 .*NEEDS HUMAN")  # R3-3: not `shipped`

    def test_accept_prd_changes_resnapshots_and_logs_the_diff(self):  # R2-3
        self.launch_local()
        self.lower_risk()
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        r = self.wave("relaunch", "40", "--accept-prd-changes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        notes = [e for e in self.events("note") if "diff" in e]
        self.assertEqual(len(notes), 1)
        self.assertIn("risk", notes[0]["diff"])
        self.assertIn("risk: low", (self.state / "snapshots/040.md").read_text())
        self.self_land()
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        self.assertEqual(len(self.events("needs_human")), 1)

    def test_review_pack_holds_the_live_prd_diff(self):  # R2-4
        self.launch_local()
        path = self.prd_path(40)
        path.write_text(path.read_text() + "\nOwner aside: also rename the module.\n")
        self.work(40, "feat: work (PRD-040)")
        self.tick()
        self.assertEqual(len(self.events("review_started")), 1, self.events())
        pack = (self.state / "reviews" / "040-pack.md").read_text()
        section = pack[pack.index("## PRD changes since launch"):]
        self.assertIn("+Owner aside: also rename the module.", section)
        self.assertIn("+status: review", section)
        self.assertIn("PRD changes since launch", self.spawns()[-1]["prompt"])

    def test_gate_runs_the_snapshot_checks(self):  # F1: an unedited PRD with red work
        self.launch_local()
        self.work(40, "feat: work (PRD-040)")
        (self.wt(40) / "red.flag").write_text("1\n")
        self.git("add", "red.flag", cwd=self.wt(40))
        self.git("commit", "-q", "-m", "feat: flag (PRD-040)", cwd=self.wt(40))
        self.tick()
        self.assertEqual(len(self.events("fix_round")), 1)
        self.assertIn("AC1", self.fake_calls("resume")[-1]["text"])

    def test_check_wrapper_reaches_worktree_gate_and_reviewer(self):  # F4
        wrapper = self.root / "tools/pa-project/check.sh"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_text("#!/bin/sh\nexit 0\n")
        self.config["checks"] = {"test": "sh tools/pa-project/check.sh"}
        self.write_config()
        self.launch_local()
        self.assertTrue((self.wt(40) / "tools/pa-project/check.sh").is_file())
        self.work(40, "feat: work (PRD-040)")
        self.tick()
        started = self.events("review_started")
        self.assertEqual(len(started), 1, self.events())
        self.assertTrue((Path(started[0]["worktree"]) / "tools/pa-project/check.sh").is_file())

    def test_stall_kind_reads_the_main_checkout_prd(self):  # F14
        self.launch_local()
        wave = load("pa_wave_stall", TOOLS / "wave.py")
        ctx = wave.Ctx(self.root)
        item = wave.load_prds(ctx)[40]
        path = self.prd_path(40)
        path.write_text(path.read_text().replace("status: ready", "status: review"))
        rt = {"limit": None, "launch": self.events("launched")[-1], "relaunches": 0}
        self.assertEqual(wave.stall_kind(ctx, 40, item, rt, {"held_all": False})[0],
                         "NEEDS HUMAN")

    def test_new_project_launches_low_ids(self):  # F17
        self.put(8, slug="first", risk="low", touch="[x/]")
        self.tick()
        self.assertEqual(self.launched_ids(), [8])


class TestPublicFixText(LocalMixin, LandingCase):
    public = True

    def setUp(self):
        super().setUp()
        self.make_local()
        self.commit("base")

    def test_fix_round_text_names_no_tag(self):  # F7
        self.launch_local()
        self.work(40, "feat: work")
        (self.wt(40) / "red.flag").write_text("1\n")
        self.git("add", "red.flag", cwd=self.wt(40))
        self.git("commit", "-q", "-m", "feat: flag", cwd=self.wt(40))
        self.tick()
        text = self.fake_calls("resume")[-1]["text"]
        self.assertNotIn("tag the commits", text)
        self.assertIn("trace.py record --prd 40", text)

    def test_public_branch_name_names_no_prd(self):  # F6
        self.launch_local()
        branch = self.events("launched")[-1]["branch"]
        self.assertRegex(branch, r"^wave/[0-9a-f]{10}$")

    def test_self_landed_range_is_journalled_and_promoted_whole(self):  # F2
        self.self_land_two()
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.git("ls-tree", "-r", "--name-only", "main").split()
        self.assertIn("a40.py", files)
        self.assertIn("b40.py", files)

    def self_land_two(self):
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")
        self.launch_local(risk="low")
        wt = self.wt(40)
        for name in ("a40.py", "b40.py"):
            (wt / name).write_text("x\n")
            self.git("add", name, cwd=wt)
            self.git("commit", "-q", "-m", "feat: %s" % name, cwd=wt)
        self.git("merge", "-q", "--ff-only", self.events("launched")[-1]["branch"])
        path = self.prd_path(40)
        path.write_text(path.read_text().replace("status: ready", "status: shipped"))
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])

    def test_amend_after_landing_is_refused_until_rejournal(self):  # R2-1c, R2-5
        self.self_land_two()
        self.git("commit", "-q", "--amend", "-m", "feat: b40.py, reworded")
        before = self.git("rev-parse", "main").strip()
        r = self.wave("promote", "--prd", "40")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("trace.py rejournal --range main..day/x", r.stdout)
        self.assertEqual(self.git("rev-parse", "main").strip(), before)
        audit = subprocess.run([sys.executable, str(TRACE), "audit"], cwd=str(self.root),
                               stdout=subprocess.PIPE, universal_newlines=True, env=clean_env())
        self.assertIn("PRD-040: 1 of", audit.stdout)
        subprocess.run([sys.executable, str(TRACE), "rejournal", "--range", "main..day/x"],
                       cwd=str(self.root), env=clean_env(), check=True)
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.git("ls-tree", "-r", "--name-only", "main").split()
        self.assertIn("b40.py", files)

    def test_in_flight_rewrite_does_not_block_promote(self):  # R3-1
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")
        self.launch_local(risk="low")
        wt = self.wt(40)
        (wt / "a40.py").write_text("x\n")
        self.git("add", "a40.py", cwd=wt)
        self.git("commit", "-q", "-m", "feat: a40", cwd=wt)
        self.tick()  # the in-flight tip is journalled
        old = self.git("rev-parse", "HEAD", cwd=wt).strip()
        self.assertIn(old, [row["sha"] for row in self.journal(40)])
        (wt / "a40.py").write_text("y\n")  # a conflicted rebase or an amend: a new patch
        self.git("add", "a40.py", cwd=wt)
        self.git("commit", "-q", "--amend", "-m", "feat: a40, resolved", cwd=wt)
        self.git("merge", "-q", "--ff-only", self.events("launched")[-1]["branch"])
        path = self.prd_path(40)
        path.write_text(path.read_text().replace("status: ready", "status: shipped"))
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        # PRD-049: a rewritten row no landed commit matches (patch and subject changed)
        # is never superseded silently; the owner acknowledges it, then it lands
        self.assertEqual(self.events("landed"), [])
        human = self.events("needs_human")
        self.assertEqual(len(human), 1)
        self.assertIn(old[:10], human[0]["reason"])
        self.assertIn("supersede --prd 40", human[0]["reason"])
        self.assertNotIn("record --prd", human[0]["reason"])  # it would release nothing
        self.tick()
        self.assertEqual(len(self.events("needs_human")), 1)  # not repeated each tick
        r = subprocess.run([sys.executable, str(TRACE), "supersede", "--prd", "40", "--sha", old],
                           cwd=str(self.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, env=clean_env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.git("show", "main:a40.py").strip(), "y")

    def test_changed_amend_after_landing_clears_with_rejournal(self):  # R3-2
        self.self_land_two()
        (self.root / "b40.py").write_text("changed\n")
        self.git("add", "b40.py")
        self.git("commit", "-q", "--amend", "--no-edit")
        r = self.wave("promote", "--prd", "40")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("rejournal", r.stdout)
        r = subprocess.run([sys.executable, str(TRACE), "rejournal", "--range", "main..day/x"],
                           cwd=str(self.root), stdout=subprocess.PIPE, universal_newlines=True,
                           env=clean_env())
        self.assertIn("PRD-040", r.stdout)
        audit = subprocess.run([sys.executable, str(TRACE), "audit"], cwd=str(self.root),
                               stdout=subprocess.PIPE, universal_newlines=True, env=clean_env())
        self.assertEqual(audit.stdout, "")
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.git("show", "main:b40.py").strip(), "changed")

    def test_rebase_then_promote_after_rejournal(self):  # R2-1c
        self.self_land_two()
        self.git("switch", "-q", "main")
        (self.root / "m.txt").write_text("m\n")
        self.git("add", "m.txt")
        self.git("commit", "-q", "-m", "docs: main moves")
        self.git("switch", "-q", "day/x")
        self.git("rebase", "-q", "main")
        r = self.wave("promote", "--prd", "40")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("rejournal", r.stdout)
        subprocess.run([sys.executable, str(TRACE), "rejournal", "--range", "main..day/x"],
                       cwd=str(self.root), env=clean_env(), check=True)
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.git("ls-tree", "-r", "--name-only", "main").split()
        self.assertIn("a40.py", files)
        self.assertIn("b40.py", files)


class TestVisibleOwnerNote(LandingCase):  # R2-1a: no launch-range check in visible
    def test_owner_note_mid_flight_promotes(self):
        self.commit("base")
        self.put(40, risk="low")
        self.commit()
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")
        self.tick()
        self.assertEqual(self.launched_ids(), [40])
        (self.root / "note.md").write_text("owner note\n")
        self.git("add", "note.md")
        self.git("commit", "-q", "-m", "docs: owner note")  # untagged, after the launch
        wt = self.wt(40)
        self.git("rebase", "-q", "day/x", cwd=wt)
        (wt / "a40.py").write_text("x\n")
        self.git("add", "a40.py", cwd=wt)
        self.git("commit", "-q", "-m", "feat: a40 (PRD-040)", cwd=wt)
        self.git("merge", "-q", "--ff-only", self.events("launched")[-1]["branch"])
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.git("ls-tree", "-r", "--name-only", "main").split()
        self.assertIn("a40.py", files)
        self.assertNotIn("note.md", files)


class TestPublicPromotePr(LocalMixin, LandingCase):
    public = True

    def test_promote_pull_request_names_no_prd(self):  # F5, F6
        remote = Path(self.tmp.name).resolve() / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)],
                       check=True, env=clean_env())
        self.git("remote", "add", "origin", str(remote))
        self.make_local()
        self.config["promote"] = {"to": "main", "mode": "pr"}
        self.write_config()
        self.commit("base")
        self.git("push", "-q", "origin", "main")
        self.put(40, risk="low")
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")
        (self.root / "src").mkdir()
        (self.root / "src/a.py").write_text("a\n")
        self.git("add", "src/a.py")
        self.git("commit", "-q", "-m", "feat: a")
        subprocess.run([sys.executable, str(TRACE), "record", "--prd", "40", "--range",
                        "main..day/x", "--landed"], cwd=str(self.root), env=clean_env())
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        db = json.loads((self.state / "forge.json").read_text())
        pr = db["prs"][-1]
        self.assertEqual((pr["title"], pr["body"]), ("PRD 40", ""))
        self.assertRegex(pr["branch"], r"^promote/[0-9]{8}-[0-9]{6}$")


class TestVisiblePublic(LandingCase):
    def setUp(self):
        super().setUp()
        self.config["public"] = True
        self.write_config()
        self.commit("base")

    def test_shipped_commit_names_no_prd_and_is_journalled(self):  # F5
        self.put(40)
        self.commit("add")
        self.tick()
        branch = self.events("launched")[-1]["branch"]
        wt = self.wt(40)
        prd = wt / "product/prd/040_task.md"
        prd.write_text(prd.read_text().replace("status: ready", "status: review"))
        (wt / "src").mkdir(exist_ok=True)
        (wt / "src/a.py").write_text("a\n")
        self.git("add", ".", cwd=wt)
        self.git("commit", "-q", "-m", "feat: work", cwd=wt)
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.verdict(40, {"verdict": "PROCEED", "findings": []})
        self.tick()
        subjects = self.git("log", "--format=%s", "main")
        self.assertNotIn("PRD-", subjects)
        self.assertEqual(self.main_prd_status(40), "shipped")
        rows = (self.root / ".git/pa-trace/journal.jsonl").read_text()
        self.assertIn(self.git("rev-parse", "main").strip(), rows)
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        self.assertTrue(branch.startswith("wave/"))


class TestVisiblePublicClaim(PrCase):
    def test_claim_commit_names_no_prd(self):  # F5
        self.config["public"] = True
        self.config["claim"] = {"strategy": "git"}
        self.write_config()
        self.commit("public")
        self.git("push", "-q", "origin", "main")
        self.put(40, risk="low")
        self.commit("add")
        self.git("push", "-q", "origin", "main")
        self.tick()
        self.assertEqual(len(self.events("claimed")), 1)
        log = subprocess.run(["git", "--git-dir", str(self.remote), "log", "-1", "--format=%s",
                              "main"], stdout=subprocess.PIPE, universal_newlines=True,
                             env=clean_env()).stdout.strip()
        self.assertEqual(log, "chore: claim")


class TestPrMergedUnseen(LocalMixin, PrCase):
    public = True

    def setUp(self):
        LandingCase.setUp(self)
        self.make_local()
        self.remote = Path(self.tmp.name).resolve() / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)],
                       check=True, env=clean_env())
        self.git("remote", "add", "origin", str(self.remote))
        self.config["landing"]["mode"] = "pr"
        self.write_config()
        self.commit("base")
        self.git("push", "-q", "origin", "main")

    def test_merged_but_invisible_needs_human(self):  # F10
        self.launch_local(risk="low")
        self.work(40, "feat: work")
        wt = self.wt(40)
        self.git("push", "-q", "-u", "origin", "HEAD", cwd=wt)
        r = self.forge("open-pr", "--prd", str(self.prd_path(40)), "--base", "main", cwd=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.set_pr(checks="pass")
        self.tick()
        self.assertEqual(len(self.ops("merge")), 1)
        self.assertEqual(self.ops("merge")[0]["subject"], "Merge pull request #1")  # F6
        for _ in range(3):  # the forge says merged; the target never shows it
            self.tick()
        self.assertEqual([e["prd"] for e in self.events("needs_human")], [40])
        self.assertIn("merged on the forge", self.events("needs_human")[-1]["reason"])


class TestMigrateLocal(InitCase):  # F3, F12, F13
    def test_migrate_backs_up_untracks_and_moves_the_section(self):  # R2-6
        proj, src = self.make_project("empty"), self.make_source()
        (proj / "CLAUDE.md").write_text("# PowerAgents demo\n\n## PowerAgents\n"
                                        "- PRDs in product/prd\n\n## Why PowerAgents\nkeep\n"
                                        "\n## Other\nkeep\n")
        answers = self.tmp / "a.json"
        answers.write_text(json.dumps({"trace": "visible"}))
        self.apply(proj, src, "--answers", answers)
        (proj / "product/notes.md").write_text("owner notes\n")
        init_git(proj, "add", ".")
        init_git(proj, "commit", "-qm", "framework")
        before = init_git(proj, "ls-files").stdout.split()
        res = self.run_init("migrate-local", "--root", proj, "--public", "true")
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertEqual(init_git(proj, "ls-files").stdout.split(), before)  # printed only
        self.assertIn("git rm --cached -r -q -- .poweragents/", res.stdout)
        self.assertNotIn("-- product/\n", res.stdout)
        self.assertIn("one-time copy", res.stdout)
        self.assertIn("moved from CLAUDE.md to CLAUDE.local.md: ## PowerAgents", res.stdout)
        backups = list((proj / ".git/pa-migrate-backup").glob("*/.poweragents/config.json"))
        self.assertEqual(len(backups), 1)
        saved = json.loads(backups[0].read_text())
        self.assertEqual((saved["trace"], saved["public"]), ("local", True))  # R2-6c
        self.assertFalse(list((proj / ".git/pa-migrate-backup").glob("*/product/notes.md")))
        claude = (proj / "CLAUDE.md").read_text()
        self.assertIn("# PowerAgents demo", claude)  # an H1 is never moved
        self.assertIn("## Why PowerAgents\nkeep", claude)  # a heading that mentions it stays
        self.assertNotIn("PRDs in product/prd", claude)
        self.assertIn("## Other", claude)
        self.assertIn("PRDs in product/prd", (proj / "CLAUDE.local.md").read_text())
        self.assertNotIn("PowerAgents", (proj / ".gitignore").read_text()
                         if (proj / ".gitignore").exists() else "")
        self.assertIn("Restore", res.stdout)
        init_git(proj, "add", "-u")
        init_git(proj, "commit", "-qm", "chore: move the section")
        res = self.run_init("migrate-local", "--root", proj, "--apply")
        self.assertEqual(res.returncode, 0, res.stdout)
        tracked = init_git(proj, "ls-files").stdout.split()
        self.assertFalse([t for t in tracked if t.startswith((".poweragents/", "tools/pa/",
                                                              "product/prd/"))], tracked)
        self.assertIn("product/notes.md", tracked)  # owner documents stay tracked
        self.assertIn("# PowerAgents demo", (proj / "CLAUDE.md").read_text())
        init_git(proj, "add", "-u")
        init_git(proj, "commit", "-qm", "chore: stop tracking local tooling")
        res = self.run_init("trace", "--root", proj, "--mode", "local")
        self.assertEqual(init_git(proj, "status", "--porcelain", "--untracked-files=all")
                         .stdout.strip(), "")
        cfg = json.loads((proj / ".poweragents/config.json").read_text())
        self.assertEqual((cfg["trace"], cfg["public"]), ("local", True))

    def test_check_reports_gitignore_block_and_claude_section(self):
        proj, src = self.make_project("empty"), self.make_source()
        (proj / "CLAUDE.md").write_text("# P\n\n## PowerAgents\nx\n")
        answers = self.tmp / "a.json"
        answers.write_text(json.dumps({"trace": "visible"}))
        self.apply(proj, src, "--answers", answers)
        cfg = json.loads((proj / ".poweragents/config.json").read_text())
        cfg["trace"] = "local"
        (proj / ".poweragents/config.json").write_text(json.dumps(cfg))
        res = self.run_init("check", "--root", proj, "--source", src)
        self.assertIn(".gitignore still has the PowerAgents block", res.stdout)
        self.assertIn("CLAUDE.md has a PowerAgents section", res.stdout)

    def test_untrack_list_is_outermost_only(self):
        proj, src = self.make_project("empty"), self.make_source()
        answers = self.tmp / "a.json"
        answers.write_text(json.dumps({"trace": "visible"}))
        self.apply(proj, src, "--answers", answers)
        (proj / "product").mkdir(exist_ok=True)
        (proj / "product/notes.md").write_text("n\n")
        init_git(proj, "add", ".")
        init_git(proj, "commit", "-qm", "framework")
        res = self.run_init("trace", "--root", proj, "--mode", "local")
        lines = [l.strip() for l in res.stdout.splitlines() if "git rm --cached" in l]
        self.assertIn("git rm --cached -r -q -- product/", lines)
        self.assertFalse([l for l in lines if l.endswith("product/prd/")], lines)
        self.assertEqual(lines, sorted(lines))

    def test_agents_md_only_project_uses_the_rules_file(self):
        proj = self.make_project("empty", claude_md=False)
        (proj / "AGENTS.md").write_text("# agents\n")
        found = self.detect(proj)
        self.assertTrue(found["agents_md"])
        self.assertEqual(found["claude_section_file"], ".claude/rules/poweragents.md")


# ---------------------------------------------------------------- prd.py, forge.py

class TestPrdLocal(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve() / "repo"
        self.root.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args, cwd=None):
        proc = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t"] + list(args),
                              cwd=str(cwd or self.root), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True, env=clean_env())
        self.assertEqual(proc.returncode, 0, proc.stdout)
        return proc.stdout

    def test_next_id_from_linked_worktree(self):
        self.git("init", "-q", "-b", "main")
        exclude = self.root / ".git/info/exclude"
        exclude.parent.mkdir(parents=True, exist_ok=True)
        exclude.write_text("/.poweragents/\n/product/\n")
        (self.root / ".poweragents").mkdir()
        (self.root / ".poweragents/config.json").write_text(
            json.dumps({"prd_dir": "product/prd", "trace": "local"}))
        (self.root / "product/prd").mkdir(parents=True)
        for name in ("001_a.md", "002_b.md"):
            (self.root / "product/prd" / name).write_text("x\n")
        (self.root / "a.txt").write_text("a\n")
        self.git("add", "a.txt")
        self.git("commit", "-qm", "base")
        wt = Path(self.tmp.name).resolve() / "wt"
        self.git("worktree", "add", "-q", "-b", "side", str(wt))
        r = subprocess.run([sys.executable, str(PRD), "next-id"], cwd=str(wt),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, env=clean_env())
        self.assertEqual(r.stdout.strip(), "003", r.stderr)


PR_PRD = """---
id: PRD-044
status: review
---

# Trace modes

## Closure
- done: see tools/pa/internal.py
"""


class TestForgeTitles(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "044_x.md"
        self.path.write_text(PR_PRD)
        self.forge = load("pa_forge_titles", TOOLS / "forge.py")

    def tearDown(self):
        self.tmp.cleanup()

    def test_public_title_and_body(self):
        self.assertEqual(self.forge.pr_text(str(self.path), public=True), ("Trace modes", ""))

    def test_private_title_keeps_tag(self):
        title, body = self.forge.pr_text(str(self.path))
        self.assertEqual(title, "Trace modes (PRD-044)")
        self.assertIn("internal.py", body)


# ---------------------------------------------------------------- review round 4 (PRD-049)

def trace_cli(root, *args):
    return subprocess.run([sys.executable, str(TRACE)] + [str(a) for a in args], cwd=str(root),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          universal_newlines=True, env=clean_env())


def owner_sync(case, how):
    """P49-1: an owner commit reaches day/x by an ff-merge or a cherry-pick (never `git
    commit` on day/x), and the PRD branch, still without a commit, is synced to it."""
    case.git("switch", "-q", "-c", "side", *([] if how == "ffmerge" else ["main"]))
    (case.root / "NOTE.md").write_text("note\n")
    case.git("add", "NOTE.md")
    case.git("commit", "-q", "-m", "docs: owner note")
    case.git("switch", "-q", "day/x")
    case.git(*(["merge", "-q", "--ff-only"] if how == "ffmerge" else ["cherry-pick"]), "side")
    case.git("branch", "-q", "-D", "side")
    note = case.git("rev-parse", "day/x").strip()
    case.git("rebase", "-q", "day/x", cwd=case.wt(40))
    return note


class OwnerSyncLanding(object):
    """P49-1 scenario for local trace: owner sync, two commits, self-landing, no record."""
    def owner_sync_lands(self, how, tag=""):
        self.launch_local(risk="low", touch="[src/]")
        note = owner_sync(self, how)
        wt = self.wt(40)
        for name in ("a40", "b40"):
            (wt / "src").mkdir(exist_ok=True)
            (wt / ("src/%s.py" % name)).write_text("x\n")
            self.git("add", "src/%s.py" % name, cwd=wt)
            self.git("commit", "-q", "-m", "feat: add %s%s" % (name, tag), cwd=wt)
        self.git("merge", "-q", "--ff-only", self.events("launched")[-1]["branch"])
        path = self.prd_path(40)
        path.write_text(re.sub(r"(?m)^status: \w+", "status: shipped", path.read_text()))
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        self.assertNotIn(note, [row["sha"] for row in self.journal()])
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.git("ls-tree", "-r", "--name-only", "main").split()
        self.assertIn("src/a40.py", files)
        self.assertIn("src/b40.py", files)
        self.assertNotIn("NOTE.md", files)


class TestOwnerSyncTagged(OwnerSyncLanding, LocalMixin, LandingCase):  # P49-1, local tagged
    def setUp(self):
        super().setUp()
        self.make_local()
        self.commit("base")
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")

    def test_p49_1_owner_ffmerge_tagged_local_not_attributed(self):
        self.owner_sync_lands("ffmerge", " (PRD-040)")


class TestSelfLandingLocalPrivate(LocalMixin, LandingCase):  # P49-2: R4-1 in local+private
    def setUp(self):
        super().setUp()
        self.make_local()
        self.commit("base")
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")

    def self_land_after_tick(self, first, second):
        """runself2: commit 1, tick, commit 2, ff-merge, shipped, no record, tick."""
        self.launch_local(risk="low")
        wt = self.wt(40)
        for i, (name, subject) in enumerate((("a40.py", first), ("b40.py", second))):
            (wt / name).write_text("x\n")
            self.git("add", name, cwd=wt)
            self.git("commit", "-q", "-m", subject, cwd=wt)
            if i == 0:
                self.tick()
        self.git("merge", "-q", "--ff-only", self.events("launched")[-1]["branch"])
        path = self.prd_path(40)
        path.write_text(re.sub(r"(?m)^status: \w+", "status: shipped", path.read_text()))
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2 commits", r.stdout)
        files = self.git("ls-tree", "-r", "--name-only", "main").split()
        self.assertIn("a40.py", files)
        self.assertIn("b40.py", files)

    def test_p49_2_untagged_self_landing_promotes_all(self):
        self.self_land_after_tick("feat: a40", "feat: b40")

    def test_p49_2_mixed_tags_self_landing_promotes_all(self):
        self.self_land_after_tick("feat: a40 (PRD-040)", "feat: b40")


class TestJournalFollowUps(OwnerSyncLanding, LocalMixin, LandingCase):
    """R4-1 self landing, R4-2 rejournal, R4-3 shared subjects, R3-1 shared path."""
    public = True

    def setUp(self):
        super().setUp()
        self.make_local()
        self.commit("base")
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")

    def add(self, cwd, name, text, subject, amend=False):
        (cwd / name).parent.mkdir(parents=True, exist_ok=True)
        (cwd / name).write_text(text)
        self.git("add", name, cwd=cwd)
        self.git("commit", "-q", "-m", subject, *(["--amend"] if amend else []), cwd=cwd)
        return self.git("rev-parse", "HEAD", cwd=cwd).strip()

    def set_status(self, num, status):
        path = self.prd_path(num)
        path.write_text(re.sub(r"(?m)^status: \w+", "status: %s" % status, path.read_text()))

    def self_land(self, num=40):
        self.git("merge", "-q", "--ff-only", [e for e in self.events("launched")
                                               if e["prd"] == num][-1]["branch"])
        self.set_status(num, "shipped")
        self.set_states(**{self.session(num): "idle"})
        self.tick()

    def review_land(self, num):
        """The executor stops at review; the controller lands after PROCEED."""
        self.set_status(num, "review")
        self.set_states(**{self.session(num): "idle"})
        self.tick()
        self.assertTrue([e for e in self.events("review_started") if e["prd"] == num],
                        self.events())
        self.verdict(num, {"verdict": "PROCEED", "findings": []})
        self.tick()
        self.tick()
        self.assertIn(num, [e["prd"] for e in self.events("landed")], self.events())

    def promote(self, num):
        return self.wave("promote", "--prd", str(num))

    def readme(self):
        """A shared README.md on the promote target and the day branch."""
        self.git("switch", "-q", "main")
        self.add(self.root, "README.md", "# target\n", "docs: readme")
        self.git("switch", "-q", "day/x")
        self.git("merge", "-q", "--ff-only", "main")

    def files(self, ref="main"):
        return self.git("ls-tree", "-r", "--name-only", ref).split()

    def test_r4_1_self_landing_without_record_promotes_all(self):
        self.launch_local(risk="low")
        wt = self.wt(40)
        self.add(wt, "src/a40.py", "x = 1\n", "feat: a40")
        self.tick()  # a scheduled tick journals the first commit while the session works
        self.add(wt, "src/b40.py", "y = 1\n", "feat: b40")
        self.self_land()  # no trace.py record
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        r = self.promote(40)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2 commits", r.stdout)
        self.assertIn("src/a40.py", self.files())
        self.assertIn("src/b40.py", self.files())

    def test_r4_1_amended_tip_after_tick_is_not_silent(self):
        self.launch_local(risk="low")
        wt = self.wt(40)
        self.add(wt, "src/a40.py", "x = 1\n", "feat: a40")
        self.add(wt, "src/b40.py", "y = 1\n", "feat: b40")
        self.tick()  # both journalled
        self.add(wt, "src/b40.py", "y = 2\n", "feat: b40", amend=True)
        self.self_land()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        r = self.promote(40)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2 commits", r.stdout)
        self.assertIn("src/a40.py", self.files())
        self.assertEqual(self.git("show", "main:src/b40.py").strip(), "y = 2")

    def test_r4_1_owner_commit_on_target_not_attributed(self):
        self.launch_local(risk="low")
        wt = self.wt(40)
        self.add(wt, "src/a40.py", "x = 1\n", "feat: a40")
        self.tick()
        note = self.add(self.root, "note.md", "owner\n", "docs: owner note")  # on day/x
        self.git("rebase", "-q", "day/x", cwd=wt)
        self.add(wt, "src/b40.py", "y = 1\n", "feat: b40")
        self.self_land()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        self.assertNotIn(note, [row["sha"] for row in self.journal()])
        r = self.promote(40)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.files()
        self.assertIn("src/a40.py", files)
        self.assertIn("src/b40.py", files)
        self.assertNotIn("note.md", files)

    def test_r4_1_two_self_landings_before_a_tick_promote_all(self):
        self.launch_local(risk="low")
        wt = self.wt(40)
        branch = self.events("launched")[-1]["branch"]
        self.add(wt, "src/a40.py", "x = 1\n", "feat: a40")
        self.git("merge", "-q", "--ff-only", branch)  # an earlier landing of the same branch
        self.add(wt, "src/b40.py", "y = 1\n", "feat: b40")
        self.self_land()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        r = self.promote(40)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("2 commits", r.stdout)

    def test_r4_1_no_reflog_needs_human_then_record(self):
        self.launch_local(risk="low")
        wt = self.wt(40)
        self.add(wt, "src/a40.py", "x = 1\n", "feat: a40")
        self.git("merge", "-q", "--ff-only", self.events("launched")[-1]["branch"])
        (self.root / ".git/logs/refs/heads/day/x").unlink()
        self.set_status(40, "shipped")
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual(self.events("landed"), [])
        reason = self.events("needs_human")[-1]["reason"]
        cmd = re.search(r"trace\.py (record --prd 40 --range \S+ --landed)", reason)
        self.assertTrue(cmd, reason)
        r = trace_cli(self.root, *cmd.group(1).split())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        self.assertEqual(self.promote(40).returncode, 0)

    def test_r4_2_same_subject_rows_pair_one_to_one(self):
        self.launch_local()
        wt = self.wt(40)
        self.add(wt, "src/a40.py", "v = 1\n", "fix: review")
        self.add(wt, "src/b40.py", "v = 1\n", "fix: review")
        self.review_land(40)
        self.git("reset", "-q", "--hard", "day/x~2")
        self.add(self.root, "src/a40.py", "v = 2\n", "fix: review")
        n2 = self.add(self.root, "src/b40.py", "v = 2\n", "feat: b40 reworked")
        r = trace_cli(self.root, "rejournal", "--range", "main..day/x")
        self.assertNotIn(n2[:10], r.stdout)
        self.assertIn("PRD-040: 1 of", trace_cli(self.root, "audit").stdout)
        self.assertNotEqual(self.promote(40).returncode, 0)
        r = trace_cli(self.root, "record", "--prd", 40, "--range", "%s^..%s" % (n2, n2),
                      "--landed")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("PRD-040: 1 of", trace_cli(self.root, "audit").stdout)  # no match

    def test_p49_1_owner_ffmerge_public_not_attributed(self):
        self.owner_sync_lands("ffmerge")

    def test_p49_1_owner_cherry_pick_public_not_attributed(self):
        self.owner_sync_lands("cherry")

    def three_landed_then_rewritten(self):
        """PRD 40 lands a, b, c; by hand b is edited and c is edited and reworded."""
        self.launch_local()
        wt = self.wt(40)
        for f in "abc":
            self.add(wt, "src/%s40.py" % f, "v = 1\n", "feat: add %s40" % f)
        self.review_land(40)
        old_c = self.git("rev-parse", "day/x").strip()
        self.git("reset", "-q", "--hard", "day/x~2")
        new_b = self.add(self.root, "src/b40.py", "v = 2\n", "feat: add b40")
        new_c = self.add(self.root, "src/c40.py", "v = 2\n", "feat: add c40 module")
        r = self.promote(40)
        self.assertNotEqual(r.returncode, 0)
        return old_c, new_b, new_c

    def test_r4_2_rejournal_supersedes_only_matched_rows(self):
        old_c, new_b, new_c = self.three_landed_then_rewritten()
        r = trace_cli(self.root, "rejournal", "--range", "main..day/x")
        self.assertIn("PRD-040 %s" % new_b[:10], r.stdout)
        self.assertNotIn(new_c[:10], r.stdout)
        audit = trace_cli(self.root, "audit")
        self.assertIn("PRD-040: 1 of", audit.stdout)
        before = self.git("rev-parse", "main").strip()
        r = self.promote(40)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(old_c[:10], r.stdout)
        self.assertIn("trace.py supersede --prd 40 --sha %s" % old_c, r.stdout)
        self.assertEqual(self.git("rev-parse", "main").strip(), before)

    def test_r4_2_supersede_command_acknowledges_a_row(self):
        old_c, new_b, new_c = self.three_landed_then_rewritten()
        trace_cli(self.root, "rejournal", "--range", "main..day/x")
        r = trace_cli(self.root, "record", "--prd", 40, "--range", "%s..%s" % (new_b, new_c),
                      "--landed")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotEqual(self.promote(40).returncode, 0)  # the old c row is still lost
        r = trace_cli(self.root, "supersede", "--prd", 40, "--sha", old_c)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(trace_cli(self.root, "audit").stdout, "")
        r = trace_cli(self.root, "supersede", "--prd", 41, "--sha", old_c)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)  # not a row of PRD 41
        r = self.promote(40)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("3 commits", r.stdout)
        self.assertEqual(self.git("show", "main:src/b40.py").strip(), "v = 2")
        self.assertEqual(self.git("show", "main:src/c40.py").strip(), "v = 2")

    def land_shared_subject(self, num):
        self.put(num, touch="[src/a%d.py, README.md]" % num)
        self.tick()
        self.assertIn(num, self.launched_ids())
        wt = self.wt(num)
        (wt / "README.md").write_text((wt / "README.md").read_text() + "- module a%d\n" % num
                                      if (wt / "README.md").exists() else "- module a%d\n" % num)
        self.git("add", "README.md", cwd=wt)
        self.add(wt, "src/a%d.py" % num, "x = 1\n", "feat: add a module")
        self.review_land(num)

    def test_r4_3_ambiguous_subject_is_not_assigned(self):
        self.readme()
        self.land_shared_subject(40)
        self.land_shared_subject(41)
        self.git("switch", "-q", "main")
        self.add(self.root, "README.md", "# target\n- hotfix\n", "fix: hot")
        self.git("switch", "-q", "day/x")
        rc = subprocess.run(["git", "rebase", "-q", "main"], cwd=str(self.root),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=clean_env())
        self.assertNotEqual(rc.returncode, 0)  # README conflicts: both patches change
        env = dict(clean_env(), GIT_EDITOR="true")
        for text in ("# target\n- hotfix\n- module a40\n",
                     "# target\n- hotfix\n- module a40\n- module a41\n"):
            (self.root / "README.md").write_text(text)
            self.git("add", "README.md")
            subprocess.run(["git", "rebase", "--continue"], cwd=str(self.root), env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        shas = self.git("rev-list", "--reverse", "main..day/x").split()
        self.assertEqual(len(shas), 2)
        r = trace_cli(self.root, "rejournal", "--range", "main..day/x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("ambiguous", r.stdout + r.stderr)
        self.assertIn("trace.py record --prd N --range", r.stdout + r.stderr)
        known = [row["sha"] for row in self.journal()]
        self.assertFalse([s for s in shas if s in known])
        self.assertNotEqual(self.promote(40).returncode, 0)
        for num, sha in zip((40, 41), shas):
            r = trace_cli(self.root, "record", "--prd", num, "--range", "%s^..%s" % (sha, sha),
                          "--landed")
            self.assertEqual(r.returncode, 0, r.stderr)
        r = self.promote(40)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.files()
        self.assertIn("src/a40.py", files)
        self.assertNotIn("src/a41.py", files)

    def test_r3_1_shared_path_rebase_still_promotes(self):
        self.readme()
        for num in (40, 41):
            self.put(num, touch="[src/a%d.py, README.md]" % num)
        self.tick()
        self.assertEqual(sorted(self.launched_ids()), [40, 41])
        for num in (40, 41):
            wt = self.wt(num)
            (wt / "README.md").write_text("# target\n- module a%d\n" % num)
            self.git("add", "README.md", cwd=wt)
            self.add(wt, "src/a%d.py" % num, "x = 1\n", "feat: add a%d" % num)
        self.tick()  # both in-flight tips journalled
        self.review_land(40)
        wt = self.wt(41)
        rc = subprocess.run(["git", "rebase", "-q", "day/x"], cwd=str(wt),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=clean_env())
        self.assertNotEqual(rc.returncode, 0)
        (wt / "README.md").write_text("# target\n- module a40\n- module a41\n")
        self.git("add", "README.md", cwd=wt)
        subprocess.run(["git", "rebase", "--continue"], cwd=str(wt),
                       env=dict(clean_env(), GIT_EDITOR="true"),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.review_land(41)
        self.assertEqual(self.events("needs_human"), [])
        for num in (40, 41):
            r = self.promote(num)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.git("show", "main:README.md"),
                         "# target\n- module a40\n- module a41\n")


class TestJournalFollowUpsPack(LocalMixin, LandingCase):  # R3-3c
    def setUp(self):
        super().setUp()
        self.make_local()
        self.commit("base")

    def test_r3_3c_accepted_prd_diff_in_pack(self):
        self.launch_local()
        path = self.prd_path(40)
        path.write_text(path.read_text().replace("touch: [src/a.py]",
                                                 "touch: [src/a.py, src/b.py]"))
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual(len(self.events("needs_human")), 1)
        r = self.wave("relaunch", "40", "--accept-prd-changes")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.work(40, "feat: work (PRD-040)")
        self.set_states(**{self.session(40, "relaunched"): "idle"})
        self.tick()
        self.assertEqual(len(self.events("review_started")), 1, self.events())
        pack = (self.state / "reviews" / "040-pack.md").read_text()
        section = pack[pack.index("## PRD changes since launch"):]
        self.assertIn("+touch: [src/a.py, src/b.py]", section)
        self.assertIn("accept-prd-changes", section)


class TestJournalFollowUpsInit(InitCase):  # R3-3b
    def test_r3_3b_owner_documents_are_not_drift(self):
        proj, src = self.make_project("empty"), self.make_source()
        answers = self.tmp / "a.json"
        answers.write_text(json.dumps({"trace": "visible"}))
        self.apply(proj, src, "--answers", answers)
        (proj / "product/notes.md").write_text("owner notes\n")
        init_git(proj, "add", ".")
        init_git(proj, "commit", "-qm", "framework")
        res = self.run_init("migrate-local", "--root", proj, "--apply")
        self.assertEqual(res.returncode, 0, res.stdout)
        init_git(proj, "add", "-u")
        init_git(proj, "commit", "-qm", "chore: stop tracking local tooling")
        self.assertIn("product/notes.md", init_git(proj, "ls-files").stdout.split())
        res = self.run_init("check", "--root", proj, "--source", src)
        self.assertNotIn("tracked framework paths", res.stdout)
        (proj / "tools/pa-project").mkdir(parents=True, exist_ok=True)
        (proj / "tools/pa-project/x.sh").write_text("x\n")
        init_git(proj, "add", "-f", "tools/pa-project/x.sh")
        init_git(proj, "commit", "-qm", "tracked tool")
        res = self.run_init("check", "--root", proj, "--source", src)
        line = [l for l in res.stdout.splitlines() if "tracked framework paths" in l]
        self.assertTrue(line, res.stdout)
        self.assertIn("tools/pa-project/", line[0])
        self.assertNotIn("product/", line[0].split(":", 1)[1].replace("product/prd", ""))
        for rel in ("CLAUDE.local.md", ".claude/rules/poweragents.md"):  # force-tracked: drift
            (proj / rel).parent.mkdir(parents=True, exist_ok=True)
            (proj / rel).write_text("x\n")
            init_git(proj, "add", "-f", rel)
        init_git(proj, "commit", "-qm", "tracked local files")
        res = self.run_init("check", "--root", proj, "--source", src)
        line = [l for l in res.stdout.splitlines() if "tracked framework paths" in l]
        self.assertTrue(line, res.stdout)
        self.assertIn("CLAUDE.local.md", line[0])
        self.assertIn(".claude/rules/poweragents.md", line[0])


class TestJournalFollowUpsVisible(LandingCase):
    def test_p49_1_owner_ffmerge_visible_not_attributed(self):
        self.commit("base")
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")
        self.put(40, risk="low")
        self.commit()
        self.tick()
        self.assertEqual(self.launched_ids(), [40])
        note = owner_sync(self, "ffmerge")
        wt = self.wt(40)
        (wt / "a40.py").write_text("x\n")
        self.git("add", "a40.py", cwd=wt)
        self.git("commit", "-q", "-m", "feat: add a40 (PRD-040)", cwd=wt)
        prd = wt / "product/prd/040_task.md"
        prd.write_text(re.sub(r"(?m)^status: \w+", "status: shipped", prd.read_text()))
        self.git("add", "product/prd/040_task.md", cwd=wt)
        self.git("commit", "-q", "-m", "chore: PRD-040 shipped (PRD-040)", cwd=wt)
        self.git("merge", "-q", "--ff-only", self.events("launched")[-1]["branch"])
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        path = self.root / ".git" / "pa-trace" / "journal.jsonl"
        self.assertNotIn(note, path.read_text() if path.exists() else "")
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.git("ls-tree", "-r", "--name-only", "main").split()
        self.assertIn("a40.py", files)
        self.assertNotIn("NOTE.md", files)

    def test_p49_2_visible_untagged_without_reflog_lands_as_on_main(self):
        self.commit("base")
        self.put(40, risk="low")
        self.commit()
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")
        self.tick()
        wt = self.wt(40)
        (wt / "a40.py").write_text("x\n")
        prd = wt / "product/prd/040_task.md"
        prd.write_text(re.sub(r"(?m)^status: \w+", "status: shipped", prd.read_text()))
        self.git("add", "a40.py", "product/prd/040_task.md", cwd=wt)
        self.git("commit", "-q", "-m", "feat: a40, shipped", cwd=wt)  # untagged
        self.git("merge", "-q", "--ff-only", self.events("launched")[-1]["branch"])
        (self.root / ".git/logs/refs/heads/day/x").unlink()
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        self.assertEqual(self.events("stalled"), [])

    def test_visible_promote_unchanged(self):
        self.commit("base")
        self.put(40, risk="low")
        self.commit()
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")
        self.tick()
        self.assertEqual(self.launched_ids(), [40])
        wt = self.wt(40)
        (wt / "a40.py").write_text("x\n")
        self.git("add", "a40.py", cwd=wt)
        self.git("commit", "-q", "-m", "feat: a40 (PRD-040)", cwd=wt)
        self.tick()
        (self.root / "note.md").write_text("owner note\n")
        self.git("add", "note.md")
        self.git("commit", "-q", "-m", "docs: owner note")  # untagged, after the launch
        note = self.git("rev-parse", "HEAD").strip()
        self.git("rebase", "-q", "day/x", cwd=wt)
        (wt / "b40.py").write_text("y\n")
        prd = wt / "product/prd/040_task.md"
        prd.write_text(re.sub(r"(?m)^status: \w+", "status: shipped", prd.read_text()))
        self.git("add", "b40.py", "product/prd/040_task.md", cwd=wt)
        self.git("commit", "-q", "-m", "feat: b40 (PRD-040)", cwd=wt)
        self.git("merge", "-q", "--ff-only", self.events("launched")[-1]["branch"])
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        path = self.root / ".git" / "pa-trace" / "journal.jsonl"
        self.assertNotIn(note, path.read_text() if path.exists() else "")
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.git("ls-tree", "-r", "--name-only", "main").split()
        self.assertIn("a40.py", files)
        self.assertIn("b40.py", files)
        self.assertNotIn("note.md", files)
        self.assertIn("(PRD-040)", self.git("log", "-1", "--format=%s", "main"))


if __name__ == "__main__":
    unittest.main()
