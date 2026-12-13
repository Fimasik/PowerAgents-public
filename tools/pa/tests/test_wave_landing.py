"""Landing policies contract of tools/pa/wave.py (PRD-032).

Who lands (risk via routing), the controller's review gate, pull-request mode through
the `fake` forge, the day branch and `promote`, and `claim`. Fake launcher, fake forge,
temporary repositories with a local bare remote.
"""
import json
import os
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path

from test_wave import WaveCase, clean_env

HERE = Path(__file__).resolve().parent
FORGE = HERE.parent / "forge.py"
GREEN = '```json\n{"checks": [{"id": "AC1", "ac": "x", "cmd": "test ! -f red.flag"}]}\n```\n'


def prd_md(num, status="ready", risk="medium", cls="M", needs="[]", touch="[src/a.py]",
           owner=None):
    lines = ["---", "id: PRD-%03d" % num, "status: %s" % status]
    if owner:
        lines.append("owner: %s" % owner)
    lines += ["class: %s" % cls, "type: feature", "risk: %s" % risk, "needs: %s" % needs,
              "fixes: []", "touch: %s" % touch, "created: 2026-12-08", "---", "",
              "# PRD %d" % num, "", "## Checks", GREEN,
              "## Closure", "- done: green", ""]
    return "\n".join(lines) + "\n"


class LandingCase(WaveCase):
    def setUp(self):
        super().setUp()
        self.config["landing"] = {"mode": "ff", "target": "main", "auto_merge": True,
                                  "max_fix_rounds": 2}
        self.config["promote"] = {"to": "main", "mode": "ff"}
        self.config["claim"] = {"strategy": "none"}
        self.config["forge"] = "fake"
        self.write_config()

    # repository helpers
    def put(self, num, slug="task", root=None, **kw):
        path = (root or self.root) / "product/prd" / ("%03d_%s.md" % (num, slug))
        path.write_text(prd_md(num, **kw))
        return path

    def wt(self, num):
        return self.root / ".claude/worktrees" / ("%03d" % num)

    def review_wt(self, num):
        return self.root / ".claude/worktrees" / ("%03d-review" % num)

    def session(self, num, kind="launched"):
        return [e for e in self.events(kind) if e["prd"] == num][-1]["session"]

    def set_states(self, **states):
        path = self.state / "fake-state.json"
        data = json.loads(path.read_text()) if path.exists() else {}
        data.update(states)
        self.set_fake_state(data)

    def fake_calls(self, op):
        path = self.state / "fake.jsonl"
        calls = [json.loads(l) for l in path.read_text().splitlines() if l.strip()] \
            if path.exists() else []
        return [c for c in calls if c["op"] == op]

    def tick(self):
        r = self.wave("tick")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def to_review(self, num, slug="task", red=False, status="review"):
        """What an executor does under landing `review`: work, tagged commit, stop."""
        wt = self.wt(num)
        prd = wt / "product/prd" / ("%03d_%s.md" % (num, slug))
        prd.write_text(re.sub(r"(?m)^status: \w+", "status: %s" % status, prd.read_text()))
        (wt / "src").mkdir(exist_ok=True)
        (wt / "src/a.py").write_text("x = %d\n" % time.time_ns())
        if red:
            (wt / "red.flag").write_text("1\n")
        self.git("add", ".", cwd=wt)
        self.git("commit", "-q", "-m", "feat: work (PRD-%03d)" % num, cwd=wt)
        self.set_states(**{self.session(num): "idle"})

    def verdict(self, num, data, nonce=True):
        """What the reviewer does: one verdict file with its round's nonce, then its turn ends."""
        if isinstance(data, dict) and nonce:
            prompt = [c for c in self.fake_calls("spawn") if c["prd"] == num][-1]["prompt"]
            data = dict(data, nonce=re.search(r'"nonce": "([0-9a-f]+)"', prompt).group(1))
        started = [e for e in self.events("review_started") if e["prd"] == num][-1]
        path = Path(started["worktree"]) / ".pa-reviews" / ("%03d.json" % num)  # made by the controller
        path.write_text(data if isinstance(data, str) else json.dumps(data))
        self.set_states(**{self.session(num, "review_started"): "idle"})

    def main_prd_status(self, num, slug="task", ref="main"):
        text = self.git("show", "%s:product/prd/%03d_%s.md" % (ref, num, slug))
        return re.search(r"(?m)^status: (\w+)", text).group(1)

    def launch_one(self, num=40, **kw):
        self.put(num, **kw)
        self.commit()
        self.tick()
        self.assertEqual(self.launched_ids(), [num])


FIX = {"verdict": "FIX", "findings": [{"severity": "high", "title": "no handler",
                                       "where": "src/a.py:1", "scenario": "x -> crash"}]}


class WhoLands(LandingCase):
    def test_low_risk_lands_itself_and_no_reviewer_is_spawned(self):
        self.launch_one(risk="low")
        prompt = (self.state / "prompts" / "040.md").read_text()
        self.assertIn("`self`", prompt)
        self.land(40)
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])
        self.assertEqual(len(self.spawns()), 1)
        self.assertEqual(self.events("review_started"), [])

    def test_medium_risk_stops_at_review_and_a_reviewer_runs_in_a_detached_worktree(self):
        self.launch_one(risk="medium")
        self.assertIn("`review`", (self.state / "prompts" / "040.md").read_text())
        self.to_review(40)
        self.tick()
        started = self.events("review_started")
        self.assertEqual(len(started), 1)
        rwt = self.review_wt(40)
        self.assertEqual(Path(started[0]["worktree"]).resolve(), rwt.resolve())
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD", cwd=rwt).strip(), "HEAD")
        spawn = self.spawns()[-1]
        self.assertIn("fable", spawn["model"])
        self.assertEqual(spawn["effort"], "medium")
        deny = json.loads((rwt / ".claude/settings.local.json").read_text())["permissions"]["deny"]
        self.assertIn("Edit", deny)
        self.assertIn("NotebookEdit", deny)
        self.assertTrue((self.wt(40) / "product").is_dir())  # executor worktree untouched

    def test_review_worktree_is_removed_after_the_verdict_and_leftovers_reach_the_inbox(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        (self.review_wt(40) / "stray.txt").write_text("left behind\n")
        self.verdict(40, {"verdict": "BLOCKED", "findings": []})
        self.tick()
        self.assertFalse(self.review_wt(40).exists())
        self.assertIn("stray.txt", (self.state / "inbox" / "040.md").read_text())

    def test_reviewer_effort_is_high_for_class_l(self):
        self.launch_one(cls="L")
        self.to_review(40)
        self.tick()
        self.assertEqual(self.spawns()[-1]["effort"], "high")


class Gate(LandingCase):
    def test_proceed_controller_writes_shipped_and_fast_forwards(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        self.verdict(40, {"verdict": "PROCEED", "findings": []})
        self.tick()
        self.assertEqual(self.main_prd_status(40), "shipped")
        subject = self.git("log", "-1", "--format=%s", "main").strip()
        self.assertEqual(subject, "chore: PRD-040 shipped (PRD-040)")
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])

    def test_shipped_commit_carries_only_the_prd_file(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        (self.wt(40) / "sneaked.txt").write_text("not reviewed\n")
        self.git("add", "sneaked.txt", cwd=self.wt(40))
        self.verdict(40, {"verdict": "PROCEED", "findings": []})
        self.tick()
        self.assertEqual(self.events("review_verdict")[-1]["verdict"], "stale")
        self.tick()  # the gate runs again and finds the tree unclean
        self.assertIn("not clean", self.fake_calls("resume")[-1]["text"])
        self.assertNotIn("sneaked.txt", self.git("ls-tree", "-r", "--name-only", "main").split())
        self.assertEqual(self.main_prd_status(40), "ready")

    def test_mechanical_red_returns_findings_without_a_reviewer(self):
        self.launch_one()
        self.to_review(40, red=True)
        self.tick()
        self.assertEqual(self.events("review_started"), [])
        rounds = self.events("fix_round")
        self.assertEqual(len(rounds), 1)
        resumed = self.fake_calls("resume")
        self.assertEqual(resumed[-1]["session"], self.session(40))
        self.assertIn("AC1", resumed[-1]["text"])

    def test_config_check_red_is_a_mechanical_finding(self):
        self.config["checks"] = {"test": "echo boom; exit 1"}
        self.write_config()
        self.commit("config")
        self.launch_one()
        self.to_review(40)
        self.tick()
        self.assertEqual(self.events("review_started"), [])
        self.assertIn("boom", self.fake_calls("resume")[-1]["text"])

    def test_fix_resumes_the_executor_with_findings_and_counts_the_round(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        self.verdict(40, FIX)
        self.tick()
        self.assertEqual(len(self.events("fix_round")), 1)
        self.assertIn("no handler", self.fake_calls("resume")[-1]["text"])
        self.assertEqual(self.main_prd_status(40), "ready")

    def test_third_fix_needs_a_human_and_nothing_is_merged(self):
        self.launch_one()
        before = self.git("rev-parse", "main").strip()
        for _ in range(3):
            self.to_review(40)
            self.tick()
            self.verdict(40, FIX)
            self.tick()
        self.assertEqual(len(self.events("fix_round")), 2)
        self.assertEqual(len(self.events("needs_human")), 1)
        self.assertEqual(self.git("rev-parse", "main").strip(), before)
        self.assertIn("NEEDS HUMAN", self.wave("status").stdout)

    def test_blocked_needs_a_human(self):
        self.launch_one()
        before = self.git("rev-parse", "main").strip()
        self.to_review(40)
        self.tick()
        self.verdict(40, {"verdict": "BLOCKED", "findings": []})
        self.tick()
        self.assertEqual(len(self.events("needs_human")), 1)
        self.assertEqual(self.git("rev-parse", "main").strip(), before)

    def test_missing_verdict_is_retried_once_then_needs_a_human(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        self.set_states(**{self.session(40, "review_started"): "idle"})  # no file written
        self.tick()
        self.assertEqual(self.events("needs_human"), [])
        self.tick()  # the gate runs again
        self.assertEqual(len(self.events("review_started")), 2)
        self.set_states(**{self.session(40, "review_started"): "idle"})
        self.tick()
        self.assertEqual(len(self.events("needs_human")), 1)

    def test_malformed_verdict_counts_as_no_verdict(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        self.verdict(40, '{"verdict": "MAYBE"')
        self.tick()
        verdicts = self.events("review_verdict")
        self.assertEqual(verdicts[-1]["verdict"], "none")
        self.assertEqual(self.events("needs_human"), [])

    def test_verdict_without_the_rounds_nonce_is_no_verdict(self):
        self.launch_one()
        before = self.git("rev-parse", "main").strip()
        self.to_review(40)
        self.tick()
        self.verdict(40, {"verdict": "PROCEED", "findings": []}, nonce=False)
        self.tick()
        self.assertEqual(self.events("review_verdict")[-1]["verdict"], "none")
        self.assertEqual(self.git("rev-parse", "main").strip(), before)

    def test_proceed_for_a_head_that_moved_does_not_land_and_reviews_again(self):
        self.launch_one()
        before = self.git("rev-parse", "main").strip()
        self.to_review(40)
        self.tick()
        self.to_review(40)  # a commit after the reviewer started
        self.verdict(40, {"verdict": "PROCEED", "findings": []})
        self.tick()
        self.assertEqual(self.events("review_verdict")[-1]["verdict"], "stale")
        self.assertEqual(self.git("rev-parse", "main").strip(), before)
        self.tick()
        self.assertEqual(len(self.events("review_started")), 2)

    def test_the_nonce_is_not_left_in_the_state_directory(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        prompt = [c for c in self.fake_calls("spawn") if c["prd"] == 40][-1]["prompt"]
        nonce = re.search(r'"nonce": "([0-9a-f]+)"', prompt).group(1)
        self.assertFalse((self.state / "prompts" / "040-review.md").exists())
        self.assertNotIn(nonce, (self.state / "events.jsonl").read_text())

    def test_executor_settings_deny_the_controller_state(self):
        self.launch_one()
        deny = json.loads((self.wt(40) / ".claude/settings.local.json").read_text())[
            "permissions"]["deny"]
        self.assertIn("Write(/%s/**)" % self.state.resolve(), deny)
        self.assertIn("Read(/%s/**)" % self.state.resolve(), deny)

    def test_proceed_after_the_target_moved_rebases_then_lands(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        (self.root / "other.txt").write_text("moved\n")
        self.git("add", "other.txt")
        self.git("commit", "-q", "-m", "other work")
        self.verdict(40, {"verdict": "PROCEED", "findings": []})
        self.tick()
        self.assertEqual(self.main_prd_status(40), "shipped")
        self.assertIn("other work", self.git("log", "--format=%s", "main"))


class PrCase(LandingCase):
    def setUp(self):
        super().setUp()
        self.remote = Path(self.tmp.name).resolve() / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.remote)],
                       check=True, env=clean_env())
        self.git("remote", "add", "origin", str(self.remote))
        self.config["landing"]["mode"] = "pr"
        self.config["claim"] = {"strategy": "none"}
        self.write_config()
        self.commit("base")
        self.git("push", "-q", "origin", "main")

    def forge(self, *args, cwd=None):
        r = subprocess.run([sys.executable, str(FORGE)] + list(args), cwd=str(cwd or self.root),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, env=clean_env())
        return r

    def forge_db(self):
        path = self.state / "forge.json"
        return json.loads(path.read_text()) if path.exists() else {"prs": [], "calls": []}

    def set_pr(self, **fields):
        db = self.forge_db()
        db["prs"][-1].update(fields)
        (self.state / "forge.json").write_text(json.dumps(db))

    def ops(self, op):
        return [c for c in self.forge_db()["calls"] if c["op"] == op]

    def launch_pr(self, risk):
        self.put(40, risk=risk)
        self.commit()
        self.git("push", "-q", "origin", "main")
        self.tick()
        self.assertEqual(self.launched_ids(), [40])
        self.assertIn("`pr`", (self.state / "prompts" / "040.md").read_text())

    def open_pr(self, checks="pass"):
        wt = self.wt(40)
        self.to_review(40)
        self.git("push", "-q", "-u", "origin", "HEAD", cwd=wt)
        r = self.forge("open-pr", "--prd", "product/prd/040_task.md", "--base", "main", cwd=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.set_pr(checks=checks)


class PullRequests(PrCase):
    def test_low_risk_pull_request_merges_after_green_checks_without_a_reviewer(self):
        self.launch_pr("low")
        self.open_pr(checks="pending")
        self.tick()
        self.tick()
        self.assertEqual(self.ops("merge"), [])
        self.set_pr(checks="pass")
        self.tick()
        self.tick()
        self.assertEqual(len(self.ops("merge")), 1)
        self.assertEqual(self.events("review_started"), [])
        title = self.forge_db()["prs"][-1]["title"]
        self.assertTrue(title.endswith("(PRD-040)"), title)
        self.assertIn("done: green", self.forge_db()["prs"][-1]["body"])

    def test_medium_risk_pull_request_merges_only_after_proceed(self):
        self.launch_pr("medium")
        self.open_pr()
        self.tick()
        self.assertEqual(len(self.events("review_started")), 1)
        self.tick()
        self.assertEqual(self.ops("merge"), [])
        self.verdict(40, {"verdict": "PROCEED", "findings": []})
        self.tick()
        self.tick()
        self.assertEqual(len(self.ops("merge")), 1)
        remote_status = subprocess.run(
            ["git", "--git-dir", str(self.remote), "show",
             "prd/040-task:product/prd/040_task.md"], stdout=subprocess.PIPE,
            universal_newlines=True, env=clean_env()).stdout
        self.assertIn("status: shipped", remote_status)

    def test_merge_is_bound_to_the_local_head(self):
        self.launch_pr("low")
        self.open_pr()
        self.tick()
        self.set_pr(head="0" * 40)  # someone pushed to the pull request meanwhile
        self.tick()
        merges = self.ops("merge")
        self.assertEqual(len(merges), 1)
        self.assertEqual(merges[0]["head"], self.git("rev-parse", "prd/040-task").strip())
        self.assertEqual(self.forge_db()["prs"][-1]["state"], "OPEN")

    def test_red_pull_request_checks_block_the_merge(self):
        self.launch_pr("low")
        self.open_pr(checks="fail")
        self.tick()
        self.tick()
        self.assertEqual(self.ops("merge"), [])
        self.assertEqual(len(self.events("fix_round")), 1)

    def test_auto_merge_false_labels_instead_of_merging(self):
        self.config["landing"]["auto_merge"] = False
        self.write_config()
        self.commit("config")
        self.git("push", "-q", "origin", "main")
        self.launch_pr("low")
        self.open_pr()
        self.tick()
        self.tick()
        self.assertEqual(self.ops("merge"), [])
        self.assertEqual([c["name"] for c in self.ops("label")], ["ready-for-human"])

    def test_landed_is_detected_from_the_fetched_target(self):
        self.launch_pr("low")
        self.open_pr()
        self.tick()
        self.tick()
        self.git("push", "-q", "origin", "prd/040-task:main")  # what the forge merge does
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])


class Forge(unittest.TestCase):
    def test_gh_adapter_without_gh_fails_with_one_line(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", tmp], check=True, env=clean_env())
            Path(tmp, ".poweragents").mkdir()
            Path(tmp, ".poweragents/config.json").write_text('{"forge": "gh"}')
            env = clean_env({"PATH": "/nonexistent"})
            r = subprocess.run([sys.executable, str(FORGE), "find-pr", "x"], cwd=tmp, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               universal_newlines=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(len(r.stderr.strip().splitlines()), 1, r.stderr)
            self.assertIn("gh", r.stderr)


class DayBranch(LandingCase):
    def setUp(self):
        super().setUp()
        self.put(40, risk="low")
        self.put(41, slug="next", risk="low", touch="[src/b.py]")
        self.commit("base")

    def day_commit(self, subject, files):
        for rel, body in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
            self.git("add", rel)
        self.git("commit", "-q", "-m", subject)

    def ship(self, num, slug="task"):
        rel = "product/prd/%03d_%s.md" % (num, slug)
        text = (self.root / rel).read_text().replace("status: ready", "status: shipped")
        self.day_commit("chore: PRD-%03d shipped (PRD-%03d)" % (num, num), {rel: text})

    def start_day(self):
        r = self.wave("branch", "start", "day/x")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git("switch", "-q", "day/x")

    def test_branch_start_writes_only_the_local_config(self):
        shared = (self.root / ".poweragents/config.json").read_text()
        self.start_day()
        self.assertEqual((self.root / ".poweragents/config.json").read_text(), shared)
        local = json.loads((self.root / ".poweragents/config.local.json").read_text())
        self.assertEqual(local["landing"]["target"], "day/x")
        self.assertEqual(self.git("status", "--porcelain").strip(), "")
        self.assertEqual(self.git("rev-parse", "day/x").strip(), self.git("rev-parse", "main").strip())
        self.put(42, slug="dayonly", risk="low", touch="[d/]")
        self.day_commit("docs: add PRD-042", {"product/prd/042_dayonly.md":
                                              (self.root / "product/prd/042_dayonly.md").read_text()})
        self.assertIn("042", self.wave("status").stdout)

    def test_promote_all_fast_forwards_the_shared_branch(self):
        self.start_day()
        self.day_commit("feat: a (PRD-040)", {"src/a.py": "a\n"})
        r = self.wave("promote", "--all")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.git("rev-parse", "main").strip(), self.git("rev-parse", "day/x").strip())
        self.assertEqual(len(self.events("promoted")), 1)

    def test_promote_prd_cherry_picks_only_tagged_commits(self):
        self.start_day()
        self.day_commit("feat: a (PRD-040)", {"src/a.py": "a\n"})
        self.ship(40)
        self.day_commit("feat: b (PRD-041)", {"src/b.py": "b\n"})
        self.day_commit("misc: untagged", {"c.txt": "c\n"})
        r = self.wave("promote", "--prd", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = self.git("ls-tree", "-r", "--name-only", "main").split()
        self.assertIn("src/a.py", files)
        self.assertNotIn("src/b.py", files)
        self.assertNotIn("c.txt", files)
        self.assertEqual(self.main_prd_status(40), "shipped")

    def test_promote_prd_carries_a_prd_file_authored_on_the_day_branch(self):
        self.start_day()
        rel = "product/prd/042_dayonly.md"
        self.day_commit("docs: add PRD-042", {rel: prd_md(42, risk="low", touch="[d/]")})
        building = prd_md(42, status="building", risk="low", touch="[d/]")
        self.day_commit("feat: d (PRD-042)", {"d/x.txt": "d\n", rel: building})
        self.day_commit("chore: PRD-042 shipped (PRD-042)",
                        {rel: building.replace("status: building", "status: shipped")})
        r = self.wave("promote", "--prd", "42")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.main_prd_status(42, slug="dayonly"), "shipped")
        self.assertIn("d/x.txt", self.git("ls-tree", "-r", "--name-only", "main").split())

    def test_promote_prd_refuses_unmet_needs(self):
        rel = "product/prd/041_next.md"
        (self.root / rel).write_text(prd_md(41, risk="low", needs="[40]", touch="[src/b.py]"))
        self.commit("needs")
        self.start_day()
        self.day_commit("feat: b (PRD-041)", {"src/b.py": "b\n"})
        before = self.git("rev-parse", "main").strip()
        r = self.wave("promote", "--prd", "41")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("40", r.stdout + r.stderr)
        self.assertEqual(self.git("rev-parse", "main").strip(), before)

    def test_promote_prd_conflict_stops_and_names_the_prd(self):
        self.start_day()
        self.day_commit("feat: a (PRD-040)", {"src/a.py": "day\n"})
        self.git("switch", "-q", "main")
        self.day_commit("hotfix on main", {"src/a.py": "main\n"})
        self.git("switch", "-q", "day/x")
        before = self.git("rev-parse", "main").strip()
        r = self.wave("promote", "--prd", "40")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("PRD-040", r.stdout + r.stderr)
        self.assertEqual(self.git("rev-parse", "main").strip(), before)

    def test_promote_prd_stops_on_an_untagged_commit_inside_the_range(self):
        self.start_day()
        self.day_commit("feat: a (PRD-040)", {"src/a.py": "a\n"})
        self.day_commit("wip without tag", {"src/a2.py": "a\n"})
        self.day_commit("feat: a3 (PRD-040)", {"src/a3.py": "a\n"})
        r = self.wave("promote", "--prd", "40")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("wip without tag", r.stdout + r.stderr)


class Claim(LandingCase):
    def test_owned_by_someone_else_is_not_eligible(self):
        self.put(40, risk="low", owner="someone")
        self.commit()
        self.tick()
        self.assertEqual(self.launched_ids(), [])
        self.assertIn("someone", self.wave("status").stdout)

    def test_command_exit_1_means_not_claimed(self):
        self.config["claim"] = {"strategy": "command", "command": "exit 1"}
        self.write_config()
        self.put(40, risk="low")
        self.commit()
        self.tick()
        self.assertEqual(self.launched_ids(), [])
        self.assertEqual([e["prd"] for e in self.events("claim_lost")], [40])
        self.tick()
        self.assertEqual(len(self.events("claim_lost")), 1)

    def test_command_exit_0_claims_and_launches_with_placeholders(self):
        log = Path(self.tmp.name) / "claims.log"
        self.config["claim"] = {"strategy": "command",
                                "command": "echo {id} {user} {status} >> %s" % log}
        self.write_config()
        self.put(40, risk="low")
        self.commit()
        self.tick()
        self.assertEqual(self.launched_ids(), [40])
        self.assertEqual(log.read_text().split(), ["040", "t", "building"])
        self.assertEqual(len(self.events("claimed")), 1)

    def test_git_first_claimer_wins_second_gets_claim_lost(self):
        remote = Path(self.tmp.name).resolve() / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)],
                       check=True, env=clean_env())
        self.git("remote", "add", "origin", str(remote))
        self.config["claim"] = {"strategy": "git"}
        self.write_config()
        self.put(40, risk="low")
        self.commit()
        self.git("push", "-q", "origin", "main")
        other = Path(self.tmp.name).resolve() / "other"
        self.git("clone", "-q", str(remote), str(other))
        self.git("config", "user.name", "u2", cwd=other)
        self.git("config", "user.email", "u2@example.com", cwd=other)
        self.git("config", "core.hooksPath", "/dev/null", cwd=other)
        first = subprocess.run([sys.executable, str(HERE.parent / "wave.py"), "claim", "40"],
                               cwd=str(other), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               universal_newlines=True, env=clean_env())
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        second = self.wave("claim", "40")
        self.assertNotEqual(second.returncode, 0)
        self.assertEqual([e["prd"] for e in self.events("claim_lost")], [40])
        text = subprocess.run(["git", "--git-dir", str(remote), "show",
                               "main:product/prd/040_task.md"], stdout=subprocess.PIPE,
                              universal_newlines=True, env=clean_env()).stdout
        self.assertIn("status: building", text)
        self.assertIn("owner: u2", text)


class Config(unittest.TestCase):
    def test_example_config_has_safe_landing_promote_and_claim_defaults(self):
        c = json.loads((HERE.parent / "config.example.json").read_text())
        self.assertEqual(c["landing"]["mode"], "ff")
        self.assertIs(c["landing"]["auto_merge"], True)
        self.assertEqual(c["landing"]["max_fix_rounds"], 2)
        self.assertEqual(c["claim"]["strategy"], "")
        self.assertIn("to", c["promote"])

    def test_review_profile_is_lean_plus_edit_denies(self):
        lean = json.loads((HERE.parent / "profiles/lean.json").read_text())
        review = json.loads((HERE.parent / "profiles/review.json").read_text())
        deny = review["permissions"]["deny"]
        for rule in lean["permissions"]["deny"] + ["Edit", "NotebookEdit"]:
            self.assertIn(rule, deny)
        self.assertNotIn("ToolSearch", deny)


class FixRound1(LandingCase):
    """Evaluator findings of review round 1 (2026-12-08), each reproduced first."""

    def test_dirty_worktree_is_not_gated(self):
        self.launch_one()
        before = self.git("rev-parse", "main").strip()
        self.to_review(40, red=True)              # the committed head is red
        (self.wt(40) / "red.flag").unlink()       # an uncommitted deletion makes the tree green
        self.tick()
        self.assertEqual(self.events("review_started"), [])
        self.assertEqual(len(self.events("fix_round")), 1)
        self.assertIn("not clean", self.fake_calls("resume")[-1]["text"])
        self.assertEqual(self.git("rev-parse", "main").strip(), before)

    def test_uncommitted_prd_edit_after_review_never_lands(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        prd = self.wt(40) / "product/prd/040_task.md"
        prd.write_text(prd.read_text().replace("test ! -f red.flag", "true") + "UNREVIEWED LINE\n")
        self.verdict(40, {"verdict": "PROCEED", "findings": []})
        self.tick()
        self.assertNotIn("UNREVIEWED LINE", self.git("show", "main:product/prd/040_task.md"))
        self.assertNotEqual(self.main_prd_status(40), "shipped")

    def test_landed_commit_is_the_shipped_commit_on_the_reviewed_head(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        reviewed = self.events("review_started")[-1]["head"]
        self.verdict(40, {"verdict": "PROCEED", "findings": []})
        self.tick()
        self.assertEqual(self.git("rev-parse", "main^").strip(), reviewed)

    def test_review_settings_allow_only_the_verdict_file(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        rwt = self.review_wt(40).resolve()
        allow = json.loads((rwt / ".claude/settings.local.json").read_text())["permissions"]["allow"]
        self.assertIn("Edit(/%s/.pa-reviews/040.json)" % rwt, allow)
        self.assertFalse(any(".git" in rule for rule in allow), allow)
        self.assertIn("%s/.pa-reviews/040.json" % rwt,
                      [c for c in self.fake_calls("spawn") if c["prd"] == 40][-1]["prompt"])

    def test_verdict_in_the_state_directory_is_ignored(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        started = self.events("review_started")[-1]
        prompt = [c for c in self.fake_calls("spawn") if c["prd"] == 40][-1]["prompt"]
        nonce = re.search(r'"nonce": "([0-9a-f]+)"', prompt).group(1)
        old = self.state / "reviews" / "040.json"
        old.parent.mkdir(parents=True, exist_ok=True)
        old.write_text(json.dumps({"verdict": "PROCEED", "findings": [], "nonce": nonce}))
        self.set_states(**{started["session"]: "idle"})
        self.tick()
        self.assertEqual(self.events("review_verdict")[-1]["verdict"], "none")

    def test_a_branch_carrying_the_verdict_path_gets_no_reviewer(self):
        self.launch_one()
        wt = self.wt(40)
        (wt / ".pa-reviews").mkdir()
        os.symlink("/tmp/elsewhere.json", str(wt / ".pa-reviews" / "040.json"))
        self.git("add", ".pa-reviews", cwd=wt)
        self.git("commit", "-q", "-m", "chore: x (PRD-040)", cwd=wt)
        self.to_review(40)
        self.tick()
        self.assertEqual(self.events("review_started"), [])
        self.assertEqual(len(self.events("needs_human")), 1)
        self.assertFalse(self.review_wt(40).exists())

    def test_gate_waits_for_a_usage_limit(self):
        self.launch_one()
        self.to_review(40)
        until = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3 * 3600))
        with open(str(self.state / "events.jsonl"), "a") as fh:
            fh.write(json.dumps({"ts": "2026-12-08T10:00:00", "prd": 41, "event": "limit_hit",
                                 "reset_at": until, "kind": "five_hour"}) + "\n")
        self.tick()
        self.tick()
        self.assertEqual(self.events("review_started"), [])
        self.assertEqual(self.events("needs_human"), [])

    def test_missing_but_registered_review_worktree_does_not_block_the_retry(self):
        import shutil
        self.launch_one()
        self.to_review(40)
        self.tick()
        shutil.rmtree(str(self.review_wt(40)))  # gone from disk, still registered in git
        self.set_states(**{self.session(40, "review_started"): "idle"})
        self.tick()
        self.tick()
        self.assertEqual(len(self.events("review_started")), 2)
        self.assertEqual(self.events("needs_human"), [])

    def test_a_live_ticks_lock_is_not_taken_over(self):
        lock = self.state / "lock"
        lock.mkdir(parents=True)
        (lock / "owner").write_text("%d\n" % os.getpid())
        old = time.time() - 3600
        os.utime(str(lock), (old, old))
        r = self.wave("tick")
        self.assertIn("another tick holds the lock", r.stdout)
        self.assertTrue((lock / "owner").exists())

    def test_executor_skill_falls_back_to_pr_in_mode_pr(self):
        text = (HERE.parents[2] / ".claude/skills/prd-execution/SKILL.md").read_text()
        step = text[text.index("## 9. Landing"):text.index("## 10. Answer")]
        self.assertIn("`landing.mode` is `pr`", step)


class FixRound1Pr(PrCase):
    def test_pull_request_against_another_base_needs_a_human(self):
        self.git("branch", "release")
        self.git("push", "-q", "origin", "release")
        self.launch_pr("low")
        self.to_review(40)
        wt = self.wt(40)
        self.git("push", "-q", "-u", "origin", "HEAD", cwd=wt)
        r = self.forge("open-pr", "--prd", "product/prd/040_task.md", "--base", "release", cwd=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.set_pr(checks="pass")
        for _ in range(3):
            self.tick()
        self.assertEqual(self.ops("merge"), [])
        self.assertEqual(len(self.events("needs_human")), 1)

    def test_open_pr_default_base_is_the_main_checkouts_target(self):
        self.put(40, risk="low")
        self.commit()
        self.git("branch", "day/x")
        self.git("push", "-q", "origin", "main", "day/x")
        (self.root / ".poweragents/config.local.json").write_text(
            json.dumps({"landing": {"target": "day/x"}}))
        self.tick()
        self.assertEqual(self.launched_ids(), [40])
        self.to_review(40)
        wt = self.wt(40)
        self.git("push", "-q", "-u", "origin", "HEAD", cwd=wt)
        r = self.forge("open-pr", "--prd", "product/prd/040_task.md", cwd=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.forge_db()["prs"][-1]["base"], "day/x")

    def test_refused_merge_needs_a_human_once(self):
        self.launch_pr("low")
        self.open_pr()
        self.tick()
        self.set_pr(head="0" * 40)
        for _ in range(3):
            self.tick()
        self.assertEqual(len(self.ops("merge")), 1)
        self.assertEqual(len(self.events("needs_human")), 1)

    def test_no_checks_after_checks_were_seen_is_pending(self):
        self.launch_pr("low")
        self.open_pr(checks="pass")
        self.tick()                      # the shipped commit is pushed
        self.set_pr(checks="none")       # CI has not registered on the new head yet
        self.tick()
        self.assertEqual(self.ops("merge"), [])
        self.set_pr(checks="pass")
        self.tick()
        self.assertEqual(len(self.ops("merge")), 1)

    def test_squash_merge_subject_counts_as_landed(self):
        self.launch_pr("low")
        self.open_pr()
        self.tick()
        self.git("switch", "-q", "-c", "sq", "origin/main")
        self.git("merge", "-q", "--squash", "prd/040-task")
        self.git("commit", "-q", "-m", "PRD 40 (PRD-040) (#1)")
        self.git("push", "-q", "origin", "sq:main")
        self.git("switch", "-q", "main")
        self.tick()
        self.assertEqual([e["prd"] for e in self.events("landed")], [40])

    def test_claim_then_failed_launch_launches_after_release(self):
        self.config["claim"] = {"strategy": "git"}
        self.config["worktree"]["setup"] = "exit 1"
        self.write_config()
        self.put(40, risk="low")
        self.commit()
        self.git("push", "-q", "origin", "main")
        self.tick()
        self.assertEqual(self.launched_ids(), [])
        self.config["worktree"]["setup"] = ""
        self.write_config()
        self.wave("release", "40")
        self.tick()
        self.assertEqual(self.launched_ids(), [40])

    def test_promote_all_in_mode_pr_takes_the_fetched_day_branch(self):
        self.config["landing"]["target"] = "day/x"
        self.write_config()
        self.commit("cfg")
        self.git("push", "-q", "origin", "main")
        self.git("switch", "-q", "-c", "day/x")
        self.git("push", "-q", "-u", "origin", "day/x")
        (self.root / "src").mkdir(exist_ok=True)
        (self.root / "src/a.py").write_text("a\n")
        self.git("add", "src/a.py")
        self.git("commit", "-q", "-m", "feat: a (PRD-040)")
        self.git("push", "-q", "origin", "day/x")      # as a merged pull request: origin moves
        self.git("switch", "-q", "main")
        self.git("branch", "-f", "day/x", "main")       # the local day branch stays behind
        r = self.wave("promote", "--all")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.git("rev-parse", "main").strip(),
                         self.git("rev-parse", "origin/day/x").strip())


PROCEED = {"verdict": "PROCEED", "findings": []}


class FixRound2(LandingCase):
    """Evaluator findings of review round 2 (2026-12-08), each reproduced first."""

    def checks_cmd(self, cmd):
        path = self.put(40)
        path.write_text(path.read_text().replace("test ! -f red.flag", cmd))
        self.commit()
        self.tick()
        self.assertEqual(self.launched_ids(), [40])

    def test_checks_that_write_into_the_tree_do_not_make_the_prd_unlandable(self):
        self.checks_cmd("test ! -f red.flag && date >> build.log")
        self.to_review(40)
        self.tick()
        self.assertEqual(len(self.events("review_started")), 1)
        self.verdict(40, PROCEED)
        self.tick()
        self.assertEqual(self.main_prd_status(40), "shipped")
        self.assertEqual(self.events("needs_human"), [])
        self.assertFalse((self.wt(40) / "build.log").exists())

    def test_a_clean_up_round_without_a_commit_runs_the_gate_again(self):
        self.launch_one()
        self.to_review(40)
        (self.wt(40) / "scratch.txt").write_text("note\n")
        self.tick()
        self.assertIn("not clean", self.fake_calls("resume")[-1]["text"])
        (self.wt(40) / "scratch.txt").unlink()      # the executor's answer: nothing to commit
        self.set_states(**{self.session(40): "idle"})
        self.tick()
        self.assertEqual(len(self.events("review_started")), 1)
        self.assertEqual(self.events("stalled"), [])

    def test_the_verdict_directory_exists_and_the_template_allows_the_verdict(self):
        self.launch_one()
        self.to_review(40)
        self.tick()
        rwt = self.review_wt(40)
        self.assertTrue((rwt / ".pa-reviews").is_dir())
        r = subprocess.run("cat > %s/.pa-reviews/040.json <<'EOF'\n{}\nEOF" % rwt, shell=True)
        self.assertEqual(r.returncode, 0)
        step4 = [l for l in (HERE.parent / "templates/reviewer-prompt.md").read_text()
                 .splitlines() if l.startswith("4. ")][0]
        self.assertIn("except the verdict file", step4)

    def test_a_project_with_a_top_level_reviews_directory_passes_the_gate(self):
        self.launch_one()
        wt = self.wt(40)
        (wt / "reviews").mkdir()
        (wt / "reviews" / "notes.md").write_text("project docs\n")
        self.git("add", "reviews", cwd=wt)
        self.git("commit", "-q", "-m", "docs: reviews (PRD-040)", cwd=wt)
        self.to_review(40)
        self.tick()
        self.assertEqual(len(self.events("review_started")), 1)
        self.assertEqual(self.events("needs_human"), [])

    def test_executor_settings_deny_the_review_worktrees(self):
        self.launch_one()
        deny = json.loads((self.wt(40) / ".claude/settings.local.json").read_text())[
            "permissions"]["deny"]
        for tool in ("Read", "Edit", "Write"):
            self.assertIn("%s(/%s/.claude/worktrees/*-review/**)" % (tool, self.root), deny)

    def test_an_ignored_file_in_the_executor_worktree_does_not_decide_the_checks(self):
        with open(str(self.root / ".gitignore"), "a") as fh:
            fh.write("ok.flag\n")
        self.checks_cmd("test -f ok.flag")
        self.to_review(40)
        (self.wt(40) / "ok.flag").write_text("1\n")
        self.tick()
        self.assertEqual(self.events("review_started"), [])
        self.assertEqual(self.events("fix_round")[-1]["reason"], "mechanical red")

    def test_target_moving_again_during_the_recheck_still_lands(self):
        cmd = ("test ! -f red.flag && { C=$(git rev-parse --git-common-dir); "
               "if [ -f $C/move.flag ]; then rm $C/move.flag; "
               "git -C $C/.. commit -q --allow-empty -m other-prd-landed; fi; }")
        # `rm $C/...` is blocked by the check safety gate (PRD-045): the owner approved it
        import hashlib
        (self.state.parent / "pa-approved-checks.json").write_text(json.dumps(
            {"approved": {hashlib.sha256(cmd.encode("utf-8")).hexdigest(): {"prd": "PRD-040"}}}))
        self.checks_cmd(cmd)
        self.to_review(40)
        self.tick()
        (self.root / "other.txt").write_text("1\n")
        self.commit("other work")
        (self.state.parent / "move.flag").write_text("1\n")  # a landing during the re-check
        self.verdict(40, PROCEED)
        self.tick()
        self.assertEqual(self.events("needs_human"), [])
        self.assertEqual(self.main_prd_status(40), "shipped")
        self.assertIn("other-prd-landed", self.git("log", "--format=%s", "main"))

    def test_executor_skill_steps_8_and_9_share_the_fallback(self):
        text = (HERE.parents[2] / ".claude/skills/prd-execution/SKILL.md").read_text()
        step8 = text[text.index("## 8. Closure"):text.index("## 9. Landing")]
        self.assertNotIn("when the PRD has `risk: high`", step8)
        self.assertIn("step 9", step8)


class FixRound2Pr(PrCase):
    def test_an_unclean_worktree_in_mode_pr_is_a_fix_round(self):
        self.launch_pr("low")
        self.open_pr(checks="pass")
        (self.wt(40) / "scratch.txt").write_text("note\n")
        self.tick()
        self.tick()
        rounds = self.events("fix_round")
        self.assertGreaterEqual(len(rounds), 1)
        self.assertIn("not clean", self.fake_calls("resume")[0]["text"])
        self.assertEqual(self.ops("merge"), [])

    def test_a_shipped_commit_that_fails_needs_a_human(self):
        self.launch_pr("low")
        self.open_pr(checks="pass")
        os.chmod(str(self.wt(40) / "product/prd/040_task.md"), 0o444)
        self.tick()
        self.assertEqual(len(self.events("needs_human")), 1)
        self.tick()
        self.assertEqual(len(self.events("needs_human")), 1)
        self.assertEqual(self.ops("merge"), [])

    def test_a_second_clone_with_the_same_user_does_not_launch_a_claimed_prd(self):
        self.config["claim"] = {"strategy": "git"}
        self.write_config()
        self.put(40, risk="low")
        self.commit()
        self.git("push", "-q", "origin", "main")
        self.tick()
        self.assertEqual(self.launched_ids(), [40])
        other = Path(self.tmp.name).resolve() / "other"
        self.git("clone", "-q", str(self.remote), str(other))
        for key, value in (("user.name", "t"), ("user.email", "t@example.com"),
                           ("core.hooksPath", "/dev/null")):
            self.git("config", key, value, cwd=other)
        r = subprocess.run([sys.executable, str(HERE.parent / "wave.py"), "tick"],
                           cwd=str(other), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, env=clean_env())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        journal = other / ".git" / "pa-waves" / "events.jsonl"
        text = journal.read_text() if journal.exists() else ""
        self.assertNotIn('"launched"', text)

    def test_a_claim_push_refused_on_every_tick_is_held(self):
        self.config["claim"] = {"strategy": "git"}
        self.write_config()
        self.put(40, risk="low")
        self.commit()
        self.git("push", "-q", "origin", "main")
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\necho protected branch >&2\nexit 1\n")
        os.chmod(str(hook), 0o755)
        for _ in range(4):
            self.tick()
        self.assertEqual([e["prd"] for e in self.events("held")], [40])
        self.assertEqual(len([e for e in self.events("note") if e.get("claim")]), 2)
        self.assertIn("held", [l for l in self.wave("status").stdout.splitlines()
                               if l.startswith("040")][0])


class CliReviewerPrompt(unittest.TestCase):
    def test_reviewer_prompt_goes_through_stdin_not_argv(self):
        import importlib.util
        import tempfile
        from types import SimpleNamespace
        from unittest import mock
        spec = importlib.util.spec_from_file_location("pa_wave_l", str(HERE.parent / "wave.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            prompt = base / "p.md"
            prompt.write_text("nonce SECRET123\n")
            ctx = SimpleNamespace(path=lambda *p: base.joinpath(*p), cfg={})
            seen = {}

            def popen(cmd, **kw):
                seen["cmd"], seen["stdin"] = cmd, kw.get("stdin")
                return SimpleNamespace(pid=os.getpid())
            with mock.patch.object(mod.shutil, "which", return_value="/bin/claude"), \
                    mock.patch.object(mod.subprocess, "Popen", side_effect=popen), \
                    mock.patch.object(mod, "process_start", return_value=""):
                mod.CliLauncher(ctx).spawn({
                    "prd": 40, "worktree": tmp, "model": "m", "effort": "high",
                    "permission_mode": "auto", "prompt_file": str(prompt),
                    "stdin_prompt": True})
            self.assertNotIn("SECRET123", " ".join(seen["cmd"]))
            self.assertIn("-p", seen["cmd"])
            self.assertIsNotNone(seen["stdin"])


if __name__ == "__main__":
    unittest.main()
