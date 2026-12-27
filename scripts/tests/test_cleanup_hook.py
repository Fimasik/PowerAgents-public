"""Contract tests for scripts/hooks/cleanup-worktrees.sh (PRD-042)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "hooks" / "cleanup-worktrees.sh"
CLEANUP = Path(__file__).resolve().parents[2] / "tools" / "pa" / "cleanup.py"


def clean_env():
    """No git hook variables and no force override, so the temp repo is the test's own."""
    return {k: v for k, v in os.environ.items()
            if not k.startswith("GIT_") and k != "CLEANUP_WORKTREES_FORCE"}


@unittest.skipUnless(shutil.which("jq"), "the hook needs jq")
class CleanupHookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pa-hook-test-")).resolve()
        self.main = self.tmp / "main"
        self.main.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.main / ".gitignore").write_text("product/review/\n")
        (self.main / "a.txt").write_text("a\n")
        self.git("add", ".gitignore", "a.txt")
        self.git("commit", "-qm", "base")

    def tearDown(self):
        subprocess.run(["git", "worktree", "prune"], cwd=str(self.main), env=clean_env(),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
             "-c", "commit.gpgsign=false"] + list(args),
            cwd=str(cwd or self.main), check=True, env=clean_env(),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True).stdout

    def worktree(self, branch, merged):
        wt = self.tmp / branch.replace("/", "-")
        self.git("worktree", "add", "-q", "-b", branch, str(wt))
        (wt / ("%s.txt" % wt.name)).write_text("work\n")
        self.git("add", "%s.txt" % wt.name, cwd=wt)
        self.git("commit", "-qm", "work on %s" % branch, cwd=wt)
        if merged:
            self.git("merge", "-q", "--ff-only", branch)
        return wt

    def hook(self, command):
        return subprocess.run(
            ["sh", str(HOOK)], cwd=str(self.main), env=clean_env(),
            input=json.dumps({"tool_input": {"command": command}}),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)

    def branches(self):
        return self.git("branch", "--format=%(refname:short)").split()

    def test_push_removes_a_merged_worktree_and_saves_its_artifacts(self):
        wt = self.worktree("ship/x", merged=True)
        (wt / "product" / "review").mkdir(parents=True)
        (wt / "product" / "review" / "r.md").write_text("report\n")
        result = self.hook("git push")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse(wt.exists(), result.stdout)
        self.assertNotIn("ship/x", self.branches())
        self.assertEqual((self.main / "product" / "review" / "r.md").read_text(), "report\n")

    def test_unmerged_branch_is_kept(self):
        wt = self.worktree("ship/y", merged=False)
        result = self.hook("git push")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertTrue(wt.is_dir())
        self.assertIn("ship/y", self.branches())

    def test_a_command_that_is_not_a_push_does_nothing(self):
        wt = self.worktree("ship/x", merged=True)
        result = self.hook("git status")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(result.stdout, "")
        self.assertTrue(wt.is_dir())
        self.assertIn("ship/x", self.branches())
        self.assertFalse((self.main / ".claude").exists())


@unittest.skipUnless(shutil.which("jq"), "the hook needs jq")
class PrdBranchHookTest(CleanupHookTest):
    """PRD session branches (PRD-057 review round 1): the controller's rules decide."""

    def setUp(self):
        super().setUp()
        (self.main / "tools/pa").mkdir(parents=True)
        shutil.copy(str(CLEANUP), str(self.main / "tools/pa/cleanup.py"))
        (self.main / ".poweragents").mkdir()
        (self.main / ".poweragents/config.json").write_text(json.dumps(
            {"cleanup": {"keep_dirs": ["product/review", "notes"]}}))
        self.git("add", "tools", ".poweragents")
        self.git("commit", "-qm", "tools")
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            p.kill()
            p.wait()
        super().tearDown()

    def test_a_landed_prd_worktree_saves_the_configured_keep_dirs(self):
        wt = self.worktree("prd/030-x", merged=True)
        (wt / "notes").mkdir()  # not gitignored: a verified copy must not block the removal
        (wt / "notes/n.md").write_text("note\n")
        (wt / "product/review").mkdir(parents=True)
        (wt / "product/review/r.md").write_text("report\n")
        result = self.hook("git push")
        self.assertFalse(wt.exists(), result.stdout)
        self.assertNotIn("prd/030-x", self.branches())
        self.assertEqual((self.main / "notes/n.md").read_text(), "note\n")
        self.assertEqual((self.main / "product/review/r.md").read_text(), "report\n")

    def test_a_worktree_with_a_live_process_is_kept(self):
        wt = self.worktree("AI/prd-030-x", merged=True)
        self.procs.append(subprocess.Popen(["sleep", "60"], cwd=str(wt)))
        self.hook("git push")
        self.assertTrue(wt.is_dir())
        self.assertIn("AI/prd-030-x", self.branches())

    def test_a_branch_with_no_commit_of_its_own_is_kept_after_a_rebase_or_rename(self):
        rebased = self.tmp / "rebased"
        self.git("worktree", "add", "-q", "-b", "wave/031-a", str(rebased))
        (self.main / "b.txt").write_text("b\n")
        self.git("add", "b.txt")
        self.git("commit", "-qm", "main moves")
        self.git("rebase", "-q", "main", cwd=rebased)
        renamed = self.tmp / "renamed"
        self.git("worktree", "add", "-q", "-b", "prd/tmp", str(renamed))
        self.git("branch", "-m", "prd/tmp", "prd/032-b")
        self.hook("git push")
        self.assertTrue(rebased.is_dir())
        self.assertTrue(renamed.is_dir())
        self.assertIn("wave/031-a", self.branches())
        self.assertIn("prd/032-b", self.branches())

    def test_a_worktree_whose_controller_cleanup_is_pending_is_kept(self):
        wt = self.worktree("prd/033-c", merged=True)
        state = self.main / ".git/pa-waves"
        state.mkdir()
        rows = [{"prd": 33, "event": "launched", "worktree": str(wt), "branch": "prd/033-c"},
                {"prd": 33, "event": "landed", "cleanup": "deferred"}]
        (state / "events.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        self.hook("git push")
        self.assertTrue(wt.is_dir())
        self.assertIn("prd/033-c", self.branches())
        with open(str(state / "events.jsonl"), "a") as fh:
            fh.write(json.dumps({"prd": 33, "event": "cleaned"}) + "\n")
        self.hook("git push")
        self.assertFalse(wt.exists())


    def test_a_live_or_fresh_worktree_of_any_pattern_is_left_untouched(self):
        """PRD-059: the old patterns go through hook-take too, before anything is moved."""
        fresh = self.tmp / "ship-fresh"
        self.git("worktree", "add", "-q", "-b", "ship/fresh", str(fresh))
        live = self.worktree("worktree-live", merged=True)
        self.procs.append(subprocess.Popen(["sleep", "60"], cwd=str(live)))
        for wt in (fresh, live):
            (wt / "product/review").mkdir(parents=True)
            (wt / "product/review" / ("r-%s.md" % wt.name)).write_text("live work\n")
        result = self.hook("git push")
        self.assertEqual(result.returncode, 0, result.stdout)
        for wt in (fresh, live):
            rel = "product/review/r-%s.md" % wt.name
            self.assertTrue((wt / rel).exists(), result.stdout)
            self.assertFalse((self.main / rel).exists(), result.stdout)
        self.assertIn("ship/fresh", self.branches())
        self.assertIn("worktree-live", self.branches())

    def test_a_differing_artifact_is_saved_with_the_branch_tag(self):
        (self.main / "product/review").mkdir(parents=True)
        (self.main / "product/review/same.md").write_text("main copy\n")
        for branch, tag in (("prd/030-x", "PRD-030"), ("ship/y", "ship-y")):
            wt = self.worktree(branch, merged=True)
            (wt / "product/review").mkdir(parents=True)
            (wt / "product/review/same.md").write_text("from %s\n" % branch)
            result = self.hook("git push")
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertFalse(wt.exists(), result.stdout)
            self.assertNotIn(branch, self.branches())
            self.assertEqual((self.main / "product/review/same.md").read_text(), "main copy\n")
            self.assertEqual((self.main / ("product/review/same.%s.md" % tag)).read_text(),
                             "from %s\n" % branch)

    def test_a_silent_hook_take_failure_keeps_the_worktree(self):
        (self.main / "tools/pa/cleanup.py").write_text(
            'import sys\nsys.exit(3 if sys.argv[1] == "hook-take" else 0)\n')
        self.git("add", "tools")
        self.git("commit", "-qm", "a hook-take that fails without a word")
        for branch in ("prd/030-x", "ship/x"):
            wt = self.worktree(branch, merged=True)
            self.hook("git push")
            self.assertTrue(wt.is_dir(), branch)
            self.assertIn(branch, self.branches())
        log = (self.main / ".claude/logs/worktree-cleanup.log").read_text()
        self.assertIn("exit 3", log)
    def test_an_older_cleanup_py_without_keep_branch_still_cleans(self):
        """Review round 1: projects carry older copies of tools/pa; `keep` without --branch."""
        (self.main / "tools/pa/cleanup.py").write_text(
            "import argparse\n"
            "ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd')\n"
            "k = sub.add_parser('keep'); k.add_argument('--worktree'); k.add_argument('--main')\n"
            "h = sub.add_parser('hook-take'); h.add_argument('--main')\n"
            "h.add_argument('--branch'); h.add_argument('--worktree', default='')\n"
            "ap.parse_args()\n")
        self.git("add", "tools")
        self.git("commit", "-qm", "an older cleanup.py")
        wt = self.worktree("prd/030-x", merged=True)
        self.hook("git push")
        self.assertFalse(wt.exists())
        self.assertNotIn("prd/030-x", self.branches())
        log = (self.main / ".claude/logs/worktree-cleanup.log").read_text()
        self.assertIn("no --branch", log)

    def test_an_older_keep_that_leaves_a_differing_file_keeps_the_worktree(self):
        """Review round 2: no tag save, so the file keep left must not go with the worktree."""
        (self.main / "tools/pa/cleanup.py").write_text(
            "import argparse, sys\n"
            "ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd')\n"
            "k = sub.add_parser('keep'); k.add_argument('--worktree'); k.add_argument('--main')\n"
            "h = sub.add_parser('hook-take'); h.add_argument('--main')\n"
            "h.add_argument('--branch'); h.add_argument('--worktree', default='')\n"
            "a = ap.parse_args()\n"
            "if a.cmd == 'keep':\n"
            "    print('cleanup: differs from main, kept in the worktree: product/review/same.md',"
            " file=sys.stderr)\n")
        self.git("add", "tools")
        self.git("commit", "-qm", "an older cleanup.py")
        (self.main / "product/review").mkdir(parents=True)
        (self.main / "product/review/same.md").write_text("main copy\n")
        wt = self.worktree("prd/030-x", merged=True)
        (wt / "product/review").mkdir(parents=True)
        (wt / "product/review/same.md").write_text("only here\n")
        self.hook("git push")
        self.assertEqual((wt / "product/review/same.md").read_text(), "only here\n")
        self.assertIn("prd/030-x", self.branches())
        log = (self.main / ".claude/logs/worktree-cleanup.log").read_text()
        self.assertIn("keep left files in the worktree", log)

    def test_a_worktree_with_modified_tracked_files_moves_nothing(self):
        wt = self.worktree("prd/030-x", merged=True)
        (wt / "a.txt").write_text("changed\n")
        (wt / "product/review").mkdir(parents=True)
        (wt / "product/review/r.md").write_text("report\n")
        self.hook("git push")
        self.assertTrue((wt / "product/review/r.md").exists())
        self.assertFalse((self.main / "product/review/r.md").exists())
        log = (self.main / ".claude/logs/worktree-cleanup.log").read_text()
        self.assertIn("modified tracked files", log)


if __name__ == "__main__":
    unittest.main()
