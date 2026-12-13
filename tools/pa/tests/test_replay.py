"""Contract tests for tools/pa/replay.py. No model calls: `claude` is a stub on PATH."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "replay.py"
PRD = "product/prd/007_demo.md"

# The stub applies a prepared change (the files named in STUB_WRITE), commits it,
# appends its argv and environment to STUB_LOG and prints a result JSON.
STUB = '''#!%s
import json, os, subprocess, sys
with open(os.environ["STUB_LOG"], "a") as log:
    log.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd(),
                          "advisor_off": os.environ.get("CLAUDE_CODE_DISABLE_ADVISOR_TOOL"),
                          "claudecode": os.environ.get("CLAUDECODE")}) + "\\n")
names = [n for n in os.environ.get("STUB_WRITE", "").split(",") if n]
for name in names:
    with open(name, "w") as handle:
        handle.write("done\\n")
if names:
    subprocess.run(["git", "add", "--"] + names, check=True)
    subprocess.run(["git", "-c", "user.name=stub", "-c", "user.email=stub@localhost",
                    "commit", "-q", "-m", "feat: work (PRD-007)"], check=True)
if os.environ.get("STUB_PRD"):
    with open("product/prd/007_demo.md", "w") as handle:
        handle.write(os.environ["STUB_PRD"])
rc = int(os.environ.get("STUB_RC", "0"))
if rc:
    sys.stderr.write("boom\\n")
    sys.exit(rc)
print(json.dumps({"type": "result", "is_error": False, "total_cost_usd": 0.25,
                  "num_turns": 7, "duration_ms": 120000,
                  "usage": {"output_tokens": 900},
                  "permission_denials": [{"tool_name": "WebFetch"}]}))
''' % sys.executable

CHECKS = (
    '## Checks\n'
    '```json\n'
    '{"checks": [\n'
    ' {"id": "AC1", "ac": "first file", "cmd": "test -f one.txt"},\n'
    ' {"id": "AC2", "ac": "second file", "cmd": "test -f two.txt"},\n'
    ' {"id": "G1", "kind": "guard", "ac": "stays green", "cmd": "true"}\n'
    ']}\n'
    '```\n'
)

VERIFY = '''#!/bin/sh
p=0
if test -f one.txt; then echo "PASS V1"; p=1; else echo "FAIL V1"; fi
echo "FAIL V2"
echo "ship $1"
echo "SCORE $p/2"
'''


def prd_text(status, body=CHECKS):
    return "---\nid: PRD-007\nstatus: %s\n---\n\n# Demo\n\n%s" % (status, body)


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.repo = self.tmp / "src"
        self.out = self.tmp / "out"
        self.log = self.tmp / "stub.log"
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "claude").write_text(STUB)
        (bin_dir / "claude").chmod(0o755)
        (self.tmp / "work").mkdir()
        # no GIT_* so temp repos stay isolated when the suite runs from a git hook
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "STUB_"))}
        self.env.update(PATH="%s%s%s" % (bin_dir, os.pathsep, os.environ["PATH"]),
                        TMPDIR=str(self.tmp / "work"), STUB_LOG=str(self.log),
                        CLAUDECODE="1", STUB_WRITE="one.txt,two.txt")
        self.repo.mkdir()
        self.git("init", "-q")
        self.first = self.commit({"README.md": "first\n"}, "first")
        self.base = self.commit({PRD: prd_text("ready", "base text\n\n" + CHECKS)}, "prd")
        self.ship = self.commit({PRD: prd_text("shipped"), "shipped.txt": "real\n"}, "ship (PRD-007)")
        self.git("tag", "v1")

    # ------------------------------------------------------------ helpers

    def git(self, *args, cwd=None):
        proc = subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@localhost"] + list(args),
            cwd=str(cwd or self.repo), env=self.env, check=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        return proc.stdout.strip()

    def commit(self, files, message):
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            self.git("add", "--", name)
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def tool(self, *args, **env):
        return subprocess.run([sys.executable, str(SCRIPT)] + [str(a) for a in args],
                              cwd=str(self.repo), env=dict(self.env, **env),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True)

    def run_arm(self, arm="a", *extra, **env):
        return self.tool("run", "--prd-file", PRD, "--ship", self.ship, "--arm", arm,
                         "--model", "sonnet", "--effort", "low", "--out", self.out,
                         *extra, **env)

    def clone(self, arm="a"):
        return self.tmp / "work" / "pa-replay" / ("007-%s" % arm)

    def score(self, arm="a"):
        return json.loads((self.out / ("007-%s" % arm) / "score.json").read_text())

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def flag(self, argv, name):
        return argv[argv.index(name) + 1]

    def denied(self, argv):
        return argv[argv.index("--disallowedTools") + 1:]

    def setup_commit(self, arm="a"):
        return self.git("log", "--format=%H", "--grep=PRD-007 ready", "-1", cwd=self.clone(arm))

    def parent_of_setup(self, arm="a"):
        return self.git("rev-parse", self.setup_commit(arm) + "^", cwd=self.clone(arm))

    # ------------------------------------------------------------ clone

    def test_clone_is_detached_at_ship_parent_without_refs_or_remote(self):
        proc = self.run_arm("a", "--keep")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        clone = self.clone()
        self.assertEqual(self.parent_of_setup(), self.base)
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "HEAD", cwd=clone), "HEAD")
        self.assertEqual(self.git("for-each-ref", cwd=clone), "")
        self.assertEqual(self.git("remote", cwd=clone), "")
        self.assertNotIn(self.ship, self.git("log", "--all", "--reflog", "--format=%H", cwd=clone))

    def test_clone_starts_at_base_when_given(self):
        proc = self.run_arm("a", "--base", self.first, "--keep")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(self.parent_of_setup(), self.first)

    def test_clone_is_removed_without_keep(self):
        self.run_arm()
        self.assertFalse(self.clone().exists())

    def test_prd_is_taken_from_ship_with_status_ready(self):
        self.run_arm("a", "--keep")
        text = self.git("show", "%s:%s" % (self.setup_commit(), PRD), cwd=self.clone())
        self.assertIn("status: ready", text)
        self.assertNotIn("status: shipped", text)
        self.assertNotIn("base text", text)

    def test_prd_from_base_leaves_the_text_untouched(self):
        self.run_arm("a", "--prd-from", "base", "--keep")
        text = (self.clone() / PRD).read_text()
        self.assertEqual(text, prd_text("ready", "base text\n\n" + CHECKS))

    def test_rules_file_is_copied_and_named_in_the_prompt(self):
        rules = self.tmp / "my-rules.md"
        rules.write_text("be brief\n")
        self.run_arm("a", "--rules", rules, "--keep")
        self.assertEqual((self.clone() / ".pa-replay" / "rules.md").read_text(), "be brief\n")
        self.assertIn(".pa-replay/rules.md", self.flag(self.calls()[0]["argv"], "-p"))
        self.assertNotIn(".pa-replay", self.git("status", "--short", cwd=self.clone()))

    def test_overlay_paths_are_part_of_the_setup_commit(self):
        (self.repo / "tools").mkdir()
        (self.repo / "tools" / "today.py").write_text("x = 1\n")
        self.run_arm("a", "--overlay", "tools", "--keep")
        files = self.git("show", "--name-only", "--format=", self.setup_commit(), cwd=self.clone())
        self.assertIn("tools/today.py", files.splitlines())
        self.assertTrue((self.clone() / "tools" / "today.py").is_file())
        self.assertNotIn("tools/today.py", self.score()["files_only_ship"])

    # ------------------------------------------------------------ the CLI call

    def test_cli_receives_model_effort_and_auto_permission_mode(self):
        self.run_arm()
        call = self.calls()[0]
        argv = call["argv"]
        self.assertEqual(self.flag(argv, "--model"), "sonnet")
        self.assertEqual(self.flag(argv, "--effort"), "low")
        self.assertEqual(self.flag(argv, "--permission-mode"), "auto")
        self.assertEqual(self.flag(argv, "--output-format"), "json")
        self.assertEqual(self.flag(argv, "--allowedTools"), "Bash")
        self.assertEqual(call["advisor_off"], "1")
        self.assertIsNone(call["claudecode"])
        self.assertNotIn("--max-budget-usd", argv)

    def test_only_subagent_mode_keeps_agent_allowed(self):
        self.run_arm("s")
        self.run_arm("sub", "--mode", "subagent")
        session, subagent = [c["argv"] for c in self.calls()]
        self.assertIn("Agent", self.denied(session))
        self.assertNotIn("Agent", self.denied(subagent))
        self.assertIn("exactly ONE sub-agent", self.flag(subagent, "-p"))

    def test_budget_is_passed_and_recorded(self):
        self.run_arm("a", "--budget", "1.5")
        self.assertEqual(self.flag(self.calls()[0]["argv"], "--max-budget-usd"), "1.5")
        self.assertEqual(self.score()["budget_usd"], 1.5)

    # ------------------------------------------------------------ scoring

    def test_score_from_a_checks_block(self):
        self.run_arm(STUB_WRITE="one.txt")
        score = self.score()
        self.assertEqual((score["passed"], score["total"], score["failed_ids"]), (2, 3, ["AC2"]))
        self.assertEqual(score["cost_usd"], 0.25)
        self.assertEqual(score["turns"], 7)
        self.assertEqual(score["minutes"], 2.0)
        self.assertEqual(score["output_tokens"], 900)
        self.assertEqual(score["permission_denials"], 1)
        self.assertFalse(score["error"])

    def test_checks_edited_by_the_session_do_not_change_the_score(self):
        easy = prd_text("ready", '```json\n{"checks": [{"id": "X", "cmd": "true"}]}\n```\n')
        self.run_arm(STUB_WRITE="one.txt", STUB_PRD=easy)
        self.assertEqual(self.score()["total"], 3)

    def test_files_and_diffstat_against_the_real_commit(self):
        self.run_arm(STUB_WRITE="one.txt")
        score = self.score()
        self.assertEqual(score["files_only_replay"], ["one.txt"])
        self.assertEqual(score["files_only_ship"], ["shipped.txt"])
        self.assertIn("changed", (self.out / "007-a" / "diffstat.txt").read_text())

    def test_score_from_a_verify_script(self):
        verify = self.tmp / "verify.sh"
        verify.write_text(VERIFY)
        self.commit({PRD: prd_text("shipped", "no checks block\n")}, "old format (PRD-007)")
        ship = self.git("rev-parse", "HEAD")
        proc = self.tool("run", "--prd-file", PRD, "--ship", ship, "--arm", "v", "--model", "sonnet",
                         "--effort", "low", "--out", self.out, "--verify", verify)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        score = self.score("v")
        self.assertEqual((score["passed"], score["total"], score["failed_ids"]), (1, 2, ["V2"]))

    def test_expect_full_exits_1_on_a_partial_score(self):
        self.assertEqual(self.run_arm("a", "--expect-full", STUB_WRITE="one.txt").returncode, 1)
        self.assertEqual(self.run_arm("b", "--expect-full").returncode, 0)
        # a skipped run is judged by its stored score
        self.assertEqual(self.run_arm("a", "--expect-full").returncode, 1)

    def test_cli_error_is_a_run_with_score_0(self):
        proc = self.run_arm(STUB_RC="3")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        score = self.score()
        self.assertTrue(score["error"])
        self.assertEqual((score["passed"], score["total"]), (0, 3))
        result = json.loads((self.out / "007-a" / "result.json").read_text())
        self.assertIn("boom", result["stderr"])

    # ------------------------------------------------------------ resume

    def test_existing_result_skips_the_run(self):
        self.run_arm()
        proc = self.run_arm()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("skip", proc.stdout)
        self.assertEqual(len(self.calls()), 1)

    def test_force_reruns_and_keeps_the_old_result(self):
        self.run_arm()
        proc = self.run_arm("a", "--force", STUB_WRITE="one.txt")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertEqual(len(self.calls()), 2)
        self.assertTrue((self.out / "007-a" / "result.1.json").is_file())
        self.assertEqual(self.score()["passed"], 2)

    # ------------------------------------------------------------ fixture, compare, report

    def test_fixture_supplies_prd_ship_base_and_verify(self):
        fixtures = self.repo / "scripts" / "replay-fixtures"
        fixtures.mkdir(parents=True)
        (fixtures / "demo.json").write_text(json.dumps(
            {"prd_file": PRD, "ship": self.ship, "base": self.first,
             "prd_from": "ship", "verify": "v.sh"}))
        (fixtures / "v.sh").write_text(VERIFY)
        proc = self.tool("run", "--fixture", "demo", "--arm", "f", "--model", "sonnet",
                         "--effort", "low", "--out", self.out, "--keep")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        score = json.loads((self.out / "demo-f" / "score.json").read_text())
        self.assertEqual(score["base"], self.first)
        self.assertEqual(score["total"], 3)  # the PRD's checks block wins over verify

    def test_compare_exits_1_only_when_below_or_missing(self):
        self.run_arm("good")
        self.run_arm("same")
        self.run_arm("bad", STUB_WRITE="one.txt")

        def compare(arm, against, *extra):
            return self.tool("compare", "--arm", arm, "--against", against, "--out", self.out, *extra)

        self.assertEqual(compare("same", "good").returncode, 0)
        self.assertEqual(compare("good", "bad").returncode, 0)
        below = compare("bad", "good")
        self.assertEqual(below.returncode, 1)
        self.assertIn("2/3", below.stdout)
        self.assertEqual(compare("good", "same", "--fixtures", "007,999").returncode, 1)
        self.assertEqual(compare("nobody", "noone").returncode, 1)

    def test_report_prints_one_row_per_run(self):
        self.run_arm("alpha")
        self.run_arm("beta", STUB_WRITE="one.txt")
        proc = self.tool("report", "--out", self.out)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        rows = [l for l in proc.stdout.splitlines() if l.startswith("007")]
        self.assertEqual(len(rows), 2)
        for word in ("beta", "sonnet", "low", "session", "0.25", "2/3", "AC2"):
            self.assertIn(word, rows[1])

    def test_default_out_dir_is_under_the_git_common_dir(self):
        proc = self.tool("run", "--prd-file", PRD, "--ship", self.ship, "--arm", "d",
                         "--model", "sonnet", "--effort", "low")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertTrue((self.repo / ".git" / "pa-replay" / "007-d" / "score.json").is_file())


if __name__ == "__main__":
    unittest.main()
