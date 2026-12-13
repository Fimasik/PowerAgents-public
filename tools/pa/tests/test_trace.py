"""Contract tests for tools/pa/trace.py (PRD-044): settings, tag, the PRD-to-commit journal."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
SCRIPT = TOOLS / "trace.py"


def load(name, path):
    """A module by its file: the stdlib has a `trace` module that `import trace` could find."""
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def clean_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PA_", "BB_"))}
    return env


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve() / "repo"
        self.root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.git("config", "core.hooksPath", "/dev/null")
        (self.root / "a.txt").write_text("a\n")
        self.git("add", "a.txt")
        self.git("commit", "-q", "-m", "base")
        self.trace = load("pa_trace_test", SCRIPT)

    def tearDown(self):
        self.git("worktree", "prune", check=False)
        self.tmp.cleanup()

    def git(self, *args, cwd=None, check=True):
        proc = subprocess.run(["git"] + list(args), cwd=str(cwd or self.root),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True, env=clean_env())
        if check and proc.returncode != 0:
            raise AssertionError("git %s: %s" % (" ".join(args), proc.stdout))
        return proc.stdout.strip()

    def config(self, data, root=None):
        d = (root or self.root) / ".poweragents"
        d.mkdir(exist_ok=True)
        (d / "config.json").write_text(json.dumps(data))

    def commit(self, name, subject, cwd=None):
        cwd = cwd or self.root
        (Path(cwd) / name).write_text(name + "\n")
        self.git("add", name, cwd=cwd)
        self.git("commit", "-q", "-m", subject, cwd=cwd)
        return self.git("rev-parse", "HEAD", cwd=cwd)

    def cli(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(SCRIPT)] + list(args), cwd=str(cwd or self.root),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True, env=clean_env())

    @property
    def common(self):
        return self.root / ".git"


class TestSettings(RepoCase):
    def test_absent_keys_mean_visible_private(self):
        self.assertEqual(self.trace.settings(self.root), ("visible", False))  # no config at all
        self.config({"prd_dir": "product/prd"})
        self.assertEqual(self.trace.settings(self.root), ("visible", False))
        self.config({"trace": "local", "public": True})
        self.assertEqual(self.trace.settings(self.root), ("local", True))
        info = json.loads(self.cli("info").stdout)
        self.assertEqual((info["trace"], info["public"]), ("local", True))
        self.assertEqual(Path(info["main"]), self.root)

    def test_value_outside_the_enum_is_exit_2(self):
        self.config({"trace": "hidden"})
        self.assertEqual(self.cli("info").returncode, 2)
        self.config({"public": "yes"})
        self.assertEqual(self.cli("info").returncode, 2)

    def test_linked_worktree_reads_the_main_checkout_config(self):
        self.config({"trace": "local"})  # untracked: a linked worktree does not have it
        wt = Path(self.tmp.name).resolve() / "wt"
        self.git("worktree", "add", "-q", "-b", "side", str(wt))
        self.assertEqual(self.trace.settings(wt), ("local", False))
        info = json.loads(self.cli("info", cwd=wt).stdout)
        self.assertEqual(Path(info["prd_dir"]), self.root / "product/prd")

    def test_public_tag_is_empty(self):
        self.config({})
        self.assertEqual(self.trace.tag(44, self.root), " (PRD-044)")
        self.config({"public": True})
        self.assertEqual(self.trace.tag(44, self.root), "")
        self.assertEqual(self.cli("tag", "44").stdout, "")
        self.config({"public": False})
        self.assertEqual(self.cli("tag", "7").stdout.strip(), "(PRD-007)")


class TestJournal(RepoCase):
    def rows(self):
        path = self.common / "pa-trace" / "journal.jsonl"
        return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]

    def test_record_is_idempotent(self):
        base = self.git("rev-parse", "HEAD")
        a = self.commit("b.txt", "feat: b")
        b = self.commit("c.txt", "feat: c")
        self.assertEqual(self.trace.record(self.common, 5, [a, b]), 2)
        self.assertEqual(self.trace.record(self.common, 5, [a, b]), 0)
        r = self.cli("record", "--prd", "5", "--range", "%s..HEAD" % base)
        self.assertEqual(r.returncode, 2, r.stdout)  # already on the target: refused
        self.assertIn("--landed", r.stderr)
        r = self.cli("record", "--prd", "5", "--range", "%s..HEAD" % base, "--landed")
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = self.rows()
        self.assertEqual([row["sha"] for row in rows], [a, b])
        self.assertEqual(rows[0]["subject"], "feat: b")
        self.assertEqual(rows[0]["prd"], 5)
        self.assertIn(rows[0]["src"], ("executor", "controller", "ship", "promote", "pr"))
        self.assertTrue(rows[0]["at"])
        self.assertEqual(self.trace.owner_map(self.common), {a: 5, b: 5})

    def test_commits_reachable_from_ref(self):
        mine = self.commit("b.txt", "feat: b")
        self.git("switch", "-q", "-c", "side")
        side = self.commit("c.txt", "feat: c")
        self.git("switch", "-q", "main")
        self.trace.record(self.common, 5, [mine, side])
        self.trace.record(self.common, 6, [self.git("rev-parse", "HEAD~1")])
        self.assertEqual(self.trace.commits(self.common, 5, "refs/heads/main"), [mine])
        self.assertEqual(sorted(self.trace.commits(self.common, 5, "refs/heads/side")),
                         sorted([mine, side]))
        out = self.cli("commits", "5", "--ref", "main").stdout.split()
        self.assertEqual(out, [mine])

    def test_journal_lives_in_common_dir_outside_the_tree(self):
        wt = Path(self.tmp.name).resolve() / "wt"
        self.git("worktree", "add", "-q", "-b", "side", str(wt))
        base = self.git("rev-parse", "HEAD", cwd=wt)
        sha = self.commit("w.txt", "feat: w", cwd=wt)
        r = self.cli("record", "--prd", "9", "--range", "%s..HEAD" % base, cwd=wt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.common / "pa-trace" / "journal.jsonl").is_file())
        self.assertEqual([row["sha"] for row in self.rows()], [sha])
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all"), "")
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all", cwd=wt), "")


class TestRound1(RepoCase):  # F8 which, F9 audit and rejournal, F11 record refusal
    def test_which_names_the_prd_by_tag_or_journal(self):
        base = self.git("rev-parse", "HEAD")
        self.git("switch", "-q", "-c", "side")
        a = self.commit("b.txt", "feat: b (PRD-007)")
        b = self.commit("c.txt", "feat: c")
        self.trace.record(self.common, 9, [b])
        self.assertEqual(self.cli("which", b).stdout.split(), ["9"])
        self.assertEqual(self.cli("which", a).stdout.split(), ["7"])
        self.assertEqual(self.cli("which", "side", "--base", base).stdout.split(), ["7", "9"])

    def test_record_refuses_commits_on_the_target(self):
        self.config({"landing": {"target": "main"}})
        self.git("switch", "-q", "-c", "side")
        mine = self.commit("b.txt", "feat: b")
        r = self.cli("record", "--prd", "5", "--range", "main..side")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.cli("record", "--prd", "5", "--range", "HEAD~2..side")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.trace.owner_map(self.common), {mine: 5})

    def test_audit_and_rejournal_after_a_rebase(self):
        self.git("switch", "-q", "-c", "side")
        old = self.commit("b.txt", "feat: b")
        self.trace.record(self.common, 5, [old])
        self.git("switch", "-q", "main")
        self.commit("m.txt", "main moves")
        self.git("switch", "-q", "side")
        self.git("rebase", "-q", "main")
        new = self.git("rev-parse", "HEAD")
        self.assertNotEqual(old, new)
        self.assertIn("PRD-005", self.cli("audit").stdout)
        r = self.cli("rejournal", "--range", "main..side")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.trace.owner_map(self.common).get(new), 5)
        self.assertEqual(self.cli("audit").stdout, "")  # R2-8: the old row has a successor


class TestTexts(unittest.TestCase):  # F8, F15
    def test_skill_reads_the_config_without_trace_py(self):  # R2-7, R2-10
        text = (TOOLS.parents[1] / ".claude/skills/prd-execution/SKILL.md").read_text()
        self.assertIn("no `trace` and `public` keys, means `visible` and not public", text)
        self.assertIn("stop and ask only when it says `trace: local` or `public: true`", text)
        self.assertNotIn("never assume visible", text)
        self.assertNotIn("`promote` and replay find", text)
        self.assertIn("the replay tool by the tag only (`trace: visible`)", text)
        self.assertIn("origin/<target>..HEAD", text)

    def test_wave_skill_names_the_new_keys_and_flag(self):  # R2-3, R2-9
        text = (TOOLS.parents[1] / ".claude/skills/wave-orchestration/SKILL.md").read_text()
        self.assertIn("--accept-prd-changes", text)
        self.assertIn("`legacy_below`", text)
        self.assertNotIn("PRDs below 025", text)
        self.assertIn("legacy_below", (TOOLS / "config.example.json").read_text())

    def test_wave_constants_have_their_own_comments(self):  # R2-11
        text = (TOOLS / "wave.py").read_text()
        line = [l for l in text.splitlines() if l.startswith("MERGED_WAIT")][0]
        self.assertNotIn("claim", line)

    def test_replay_documents_visible_only(self):
        self.assertIn("trace: visible", (TOOLS / "replay.py").read_text())


class TestReplayTag(RepoCase):
    def test_task_text_without_tag_when_public(self):
        replay = load("pa_replay_test", TOOLS / "replay.py")
        inputs = {"prd_file": "product/prd/007_x.md", "number": "007", "rules": None}
        self.config({})
        self.assertIn("(PRD-007)", replay.task_text(inputs, self.root))
        self.config({"public": True})
        text = replay.task_text(inputs, self.root)
        self.assertNotIn("PRD-007)", text)
        self.assertIn("<type>: <summary>'", text)


class TestImport(unittest.TestCase):
    def test_tools_load_this_trace_not_the_stdlib_one(self):
        for name in ("wave", "init", "prd", "forge"):
            mod = load("pa_%s_import_test" % name, TOOLS / ("%s.py" % name))
            self.assertEqual(Path(mod.trace.__file__).resolve(), SCRIPT, name)


if __name__ == "__main__":
    unittest.main()
