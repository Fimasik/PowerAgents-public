"""Contract tests for scripts/hooks/cleanup-worktrees.sh (PRD-042)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "hooks" / "cleanup-worktrees.sh"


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


if __name__ == "__main__":
    unittest.main()
