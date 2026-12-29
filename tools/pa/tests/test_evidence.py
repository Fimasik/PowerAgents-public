"""Contract tests for tools/pa/evidence.py (the evidence pack /pizdej hands the evaluator)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "evidence.py"

PRD = """---
id: PRD-001
status: building
class: S
type: fix
risk: low
needs: []
fixes: []
touch: [app.py]
created: 2026-12-08
---

# Fix

## Checks
```json
{"checks": [
 {"id": "AC1", "ac": "GIVEN app WHEN read THEN it greets", "cmd": "grep -q hello app.py"},
 {"id": "AC2", "ac": "GIVEN app WHEN read THEN it waves", "cmd": "grep -q wave app.py"},
 {"id": "M1", "ac": "a human looks", "manual": "open it"},
 {"id": "G1", "kind": "guard", "ac": "stays", "cmd": "true"}
]}
```
"""


def clean_env():
    """Environment without git hook variables, so temp repos stay isolated."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def sh(cwd, *args):
    subprocess.run(list(args), cwd=str(cwd), check=True, env=clean_env(),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class PackTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        sh(self.repo, "git", "init", "-q", "-b", "main")
        sh(self.repo, "git", "config", "user.email", "t@example.com")
        sh(self.repo, "git", "config", "user.name", "t")
        (self.repo / "app.py").write_text("print('hi')\n")
        (self.repo / "old.py").write_text("x = 1\n")
        sh(self.repo, "git", "add", "app.py", "old.py")
        sh(self.repo, "git", "commit", "-q", "-m", "base")
        self.out = self.tmp / "pack.md"

    def tearDown(self):
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def config(self, checks):
        (self.repo / ".poweragents").mkdir(exist_ok=True)
        (self.repo / ".poweragents" / "config.json").write_text(json.dumps({"checks": checks}))
        sh(self.repo, "git", "add", ".poweragents/config.json")
        sh(self.repo, "git", "commit", "-q", "-m", "config")

    def change(self):
        (self.repo / "app.py").write_text("print('hello')\n")
        (self.repo / "new.py").write_text("y = 2\n")
        sh(self.repo, "git", "rm", "-q", "old.py")
        sh(self.repo, "git", "add", "app.py", "new.py")
        sh(self.repo, "git", "commit", "-q", "-m", "change")

    def pack(self, *extra, out=True):
        args = [sys.executable, str(SCRIPT), "pack", "--base", "HEAD~1"] + list(extra)
        if out:
            args += ["--out", str(self.out)]
        proc = subprocess.run(args, cwd=str(self.repo), env=clean_env(), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True)
        text = self.out.read_text() if out and self.out.exists() else ""
        return proc, text

    def test_check_results_with_exit_codes(self):
        self.config({"test": "echo all-good", "lint": ""})
        self.change()
        proc, text = self.pack()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("echo all-good", text)
        self.assertIn("exit 0", text)
        self.assertIn("all-good", text)
        self.assertNotIn("lint", text.split("## Diff stat")[0].split("## Checks")[1])

    def test_failing_check_included_and_exit_stays_zero(self):
        self.config({"test": "echo broken-thing; exit 3"})
        self.change()
        proc, text = self.pack()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("exit 3", text)
        self.assertIn("broken-thing", text)
        self.assertRegex(text, r"(?m)^- Checks green: no\b")

    def test_check_output_keeps_last_30_lines(self):
        self.config({"test": "for i in $(seq 1 50); do echo line-$i; done"})
        self.change()
        _, text = self.pack()
        self.assertIn("line-50", text)
        self.assertIn("line-21", text)
        self.assertNotIn("line-20\n", text)

    def test_file_over_cap_listed_not_inlined(self):
        self.change()
        (self.repo / "big.py").write_text("".join("v%d = %d\n" % (i, i) for i in range(40)))
        sh(self.repo, "git", "add", "big.py")
        sh(self.repo, "git", "commit", "-q", "--amend", "-m", "change")
        _, text = self.pack("--cap", "10")
        self.assertIn("big.py", text)
        self.assertNotIn("+v39 = 39", text)
        self.assertRegex(text, r"big\.py.*over the line cap")
        self.assertIn("+print('hello')", text)

    def test_new_and_deleted_files_named(self):
        self.change()
        _, text = self.pack()
        section = text.split("## New and deleted files")[1].split("\n## ")[0]
        self.assertRegex(section, r"new.*new\.py")
        self.assertRegex(section, r"deleted.*old\.py")

    def test_untracked_file_counts_as_new(self):
        (self.repo / "loose.py").write_text("z = 3\n")
        _, text = self.pack("--base", "HEAD")
        section = text.split("## New and deleted files")[1].split("\n## ")[0]
        self.assertIn("loose.py", section)
        self.assertIn("+z = 3", text)

    def test_no_prd_and_no_config(self):
        self.change()
        proc, text = self.pack()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("No PRD", text)
        self.assertIn("no `checks` configured", text)
        self.assertRegex(text, r"files? changed")

    def test_prd_checks_and_criteria_ids(self):
        (self.repo / "PRD.md").write_text(PRD)
        sh(self.repo, "git", "add", "PRD.md")
        sh(self.repo, "git", "commit", "-q", "-m", "prd")
        self.change()
        proc, text = self.pack("--prd", "PRD.md")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("PRD.md", text)
        self.assertIn("AC1, AC2, M1", text)
        self.assertRegex(text, r"AC1\s*\|\s*new\s*\|\s*PASS")
        self.assertRegex(text, r"AC2\s*\|\s*new\s*\|\s*FAIL")
        self.assertRegex(text, r"M1\s*\|\s*new\s*\|\s*MANUAL")
        self.assertRegex(text, r"(?m)^- Risk: low\b")
        self.assertRegex(text, r"(?m)^- Class: S\b")
        self.assertRegex(text, r"(?m)^- Checks green: no\b")

    def test_summary_counts_changed_lines(self):
        self.config({"test": "true"})
        self.change()
        _, text = self.pack()
        # app.py 1 out + 1 in, new.py 1 in, old.py 1 out
        self.assertRegex(text, r"(?m)^- Changed lines: 4\b")
        self.assertRegex(text, r"(?m)^- Checks green: yes\b")

    def test_blast_output_included_when_configured(self):
        self.config({"blast": "echo blast-radius-report"})
        self.change()
        _, text = self.pack()
        self.assertIn("## Blast radius", text)
        self.assertIn("blast-radius-report", text)

    def test_empty_diff_says_so(self):
        proc, text = self.pack("--base", "HEAD")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("No changes", text)
        self.assertRegex(text, r"(?m)^- Changed lines: 0\b")

    def test_default_out_goes_to_git_common_dir(self):
        self.change()
        proc, _ = self.pack(out=False)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        packs = list((self.repo / ".git" / "pa-evidence").glob("*.md"))
        self.assertEqual(len(packs), 1)
        self.assertIn(str(packs[0].name), proc.stdout)

    def test_outside_git_repo_is_an_error(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        proc = subprocess.run([sys.executable, str(SCRIPT), "pack", "--out", str(self.out)],
                              cwd=str(plain), env=clean_env(), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(proc.returncode, 2)

    # ---- review round 1 (PRD-034): base fallback, executed checks, paths, caps, config

    def test_default_base_is_merge_base_with_main(self):
        sh(self.repo, "git", "checkout", "-q", "-b", "feature")
        self.change()
        _, text = self.pack_default()
        self.assertRegex(text, r"(?m)^- Changed lines: 4\b")
        self.assertNotIn("Base warning", text)

    def pack_default(self, *extra):
        args = [sys.executable, str(SCRIPT), "pack", "--out", str(self.out)] + list(extra)
        proc = subprocess.run(args, cwd=str(self.repo), env=clean_env(), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True)
        return proc, (self.out.read_text() if self.out.exists() else "")

    def test_default_base_falls_back_to_master(self):
        sh(self.repo, "git", "branch", "-m", "main", "master")
        sh(self.repo, "git", "checkout", "-q", "-b", "feature")
        self.change()
        proc, text = self.pack_default()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertRegex(text, r"(?m)^- Changed lines: 4\b")

    def test_no_landing_target_is_an_error(self):
        sh(self.repo, "git", "branch", "-m", "main", "trunk")
        self.change()
        proc, text = self.pack_default()
        self.assertEqual(proc.returncode, 2)
        self.assertIn("pass --base", proc.stdout)
        self.assertEqual(text, "")

    def test_work_already_on_target_warns(self):
        self.change()  # committed on main: the merge base is HEAD
        proc, text = self.pack_default()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertRegex(text, r"(?m)^- Changed lines: 0\b")
        self.assertRegex(text, r"(?m)^- Base warning: .*is HEAD")

    def test_only_manual_checks_is_not_green(self):
        prd = PRD.replace('[\n {"id": "AC1"', '[\n {"id": "X"').split("## Checks")[0] + (
            '## Checks\n```json\n{"checks": [\n {"id": "M1", "ac": "a human looks", "manual": "open it"}\n]}\n```\n')
        (self.repo / "PRD.md").write_text(prd)
        sh(self.repo, "git", "add", "PRD.md")
        sh(self.repo, "git", "commit", "-q", "-m", "prd")
        self.change()
        _, text = self.pack("--prd", "PRD.md")
        self.assertRegex(text, r"(?m)^- Checks run: 0\b")
        self.assertRegex(text, r"(?m)^- Checks green: no \(no check was run\)")

    def test_no_checks_at_all_is_not_green(self):
        self.change()
        _, text = self.pack()
        self.assertRegex(text, r"(?m)^- Checks green: no \(no check was run\)")

    def test_non_ascii_path_diff_is_inlined(self):
        (self.repo / "файл.py").write_text("a = 1\n")
        sh(self.repo, "git", "add", "файл.py")
        sh(self.repo, "git", "commit", "-q", "-m", "cyr")
        (self.repo / "файл.py").write_text("a = 2\n")
        sh(self.repo, "git", "commit", "-q", "-am", "cyr change")
        _, text = self.pack()
        self.assertIn("### файл.py", text)
        self.assertIn("+a = 2", text)
        self.assertNotIn("\\321", text)

    def test_long_line_file_over_byte_cap_is_listed(self):
        (self.repo / "bundle.js").write_text("x" * 100000 + "\n")
        sh(self.repo, "git", "add", "bundle.js")
        sh(self.repo, "git", "commit", "-q", "-m", "bundle")
        _, text = self.pack()
        self.assertRegex(text, r"bundle\.js.*over the byte cap")
        self.assertNotIn("x" * 1000, text)
        self.assertLess(len(text), 20000)

    def test_binaries_listed_not_inlined_or_counted(self):
        self.change()
        (self.repo / "blob.bin").write_bytes(bytes(range(256)) * 40)
        (self.repo / "logo.png").write_bytes(b"\x89PNG\0\0" + bytes(range(256)) * 10)
        sh(self.repo, "git", "add", "logo.png")
        _, text = self.pack()
        self.assertRegex(text, r"blob\.bin`: binary, 10240 bytes")
        self.assertRegex(text, r"logo\.png`: binary")
        self.assertRegex(text, r"(?m)^- Changed lines: 4 in 5 files")
        self.assertRegex(text, r"(?m)^- Files not inlined: 2\b")

    def test_malformed_config_is_reported_not_raised(self):
        (self.repo / ".poweragents").mkdir()
        (self.repo / ".poweragents" / "config.json").write_text(
            json.dumps({"checks": ["make test"], "landing": "main"}))
        sh(self.repo, "git", "checkout", "-q", "-b", "feature")
        self.change()
        proc, text = self.pack_default()
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("config problem: `checks`", text)
        self.assertIn("config problem: `landing`", text)
        self.assertRegex(text, r"(?m)^- Checks green: no\b")

    def test_non_string_check_value_is_a_problem(self):
        self.config({"test": ["make", "test"], "lint": "true"})
        self.change()
        _, text = self.pack()
        self.assertIn("`checks.test` is not a command string", text)
        self.assertRegex(text, r"(?m)^- Checks green: no$")

    def test_failed_prd_check_shows_command_and_output(self):
        prd = PRD.replace('"cmd": "grep -q wave app.py"', '"cmd": "echo why-it-failed; exit 1"')
        (self.repo / "PRD.md").write_text(prd)
        sh(self.repo, "git", "add", "PRD.md")
        sh(self.repo, "git", "commit", "-q", "-m", "prd")
        self.change()
        _, text = self.pack("--prd", "PRD.md")
        self.assertIn("AC2 failed: `echo why-it-failed; exit 1`", text)
        self.assertIn("why-it-failed", text.split("AC2 failed")[1])

    def test_blocked_check_counts_as_failed(self):
        marker = self.tmp / "ran"
        cmd = "kill -0 $$ && touch %s" % marker
        prd = PRD.replace('"cmd": "grep -q wave app.py"', '"cmd": "%s"' % cmd)
        (self.repo / "PRD.md").write_text(prd)
        sh(self.repo, "git", "add", "PRD.md")
        sh(self.repo, "git", "commit", "-q", "-m", "prd")
        self.change()
        with mock.patch.dict(os.environ, {"PA_APPROVED_CHECKS": str(self.tmp / "allow.json")}):
            proc, text = self.pack("--prd", "PRD.md")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertFalse(marker.exists(), "blocked check was executed")
        self.assertIn("| AC2 | new | BLOCKED |", text)
        self.assertIn("AC2 blocked", text)
        self.assertIn("kill", text.split("AC2 blocked")[1])
        self.assertRegex(text, r"(?m)^- Checks green: no$")

    # ---- review round 2 (PRD-034): merge base for --base, strict target, touch, status, -z

    def test_explicit_base_diffs_from_merge_base(self):
        sh(self.repo, "git", "checkout", "-q", "-b", "feature")
        (self.repo / "app.py").write_text("print('hello')\n")
        sh(self.repo, "git", "commit", "-q", "-am", "work")
        sh(self.repo, "git", "checkout", "-q", "main")
        (self.repo / "other.txt").write_text("".join("o%d\n" % i for i in range(20)))
        sh(self.repo, "git", "add", "other.txt")
        sh(self.repo, "git", "commit", "-q", "-m", "someone else landed")
        sh(self.repo, "git", "checkout", "-q", "feature")
        _, text = self.pack("--base", "main")
        self.assertRegex(text, r"(?m)^- Changed lines: 2 in 1 files")
        self.assertNotIn("other.txt", text)

    def test_configured_target_not_a_local_branch_stops(self):
        self.config({"test": "true"})
        cfg = json.loads((self.repo / ".poweragents" / "config.json").read_text())
        cfg["landing"] = {"target": "develop"}
        (self.repo / ".poweragents" / "config.json").write_text(json.dumps(cfg))
        sh(self.repo, "git", "commit", "-q", "-am", "target develop")
        sh(self.repo, "git", "update-ref", "refs/remotes/origin/develop", "HEAD")
        sh(self.repo, "git", "checkout", "-q", "-b", "feature")
        self.change()
        proc, text = self.pack_default()
        self.assertEqual(proc.returncode, 2)
        self.assertIn("`develop` is not a local branch", proc.stdout)
        self.assertEqual(text, "")

    def prd_repo(self, status="building", touch="[app.py]"):
        prd = PRD.replace("status: building", "status: " + status).replace("touch: [app.py]", "touch: " + touch)
        (self.repo / "PRD.md").write_text(prd)
        sh(self.repo, "git", "add", "PRD.md")
        sh(self.repo, "git", "commit", "-q", "-m", "prd")

    def test_files_outside_touch_are_named(self):
        self.prd_repo()
        self.change()
        _, text = self.pack("--prd", "PRD.md")
        self.assertRegex(text, r"(?m)^- Outside touch: .*`new\.py`")
        self.assertRegex(text, r"(?m)^- Outside touch: .*`old\.py`")
        self.assertNotRegex(text, r"(?m)^- Outside touch: .*`app\.py`")

    def test_inside_touch_and_dirs_and_the_prd_itself(self):
        self.prd_repo(touch="[app.py, new.py, old.py]")
        self.change()
        (self.repo / "PRD.md").write_text((self.repo / "PRD.md").read_text() + "\n## Closure\n")
        _, text = self.pack("--prd", "PRD.md")
        self.assertRegex(text, r"(?m)^- Outside touch: none$")

    def test_shipped_status_is_reported(self):
        self.prd_repo(status="shipped")
        self.change()
        _, text = self.pack("--prd", "PRD.md")
        self.assertRegex(text, r"(?m)^- Status: shipped$")

    def test_awkward_file_names_diff_is_inlined(self):
        name = 'we"ird\\na\tme.py'
        (self.repo / name).write_text("q = 1\n")
        sh(self.repo, "git", "add", "--", name)
        sh(self.repo, "git", "commit", "-q", "-m", "awkward")
        (self.repo / name).write_text("q = 2\n")
        sh(self.repo, "git", "commit", "-q", "-am", "awkward change")
        _, text = self.pack()
        self.assertIn("### " + name, text)
        self.assertIn("+q = 2", text)
        self.assertRegex(text, r"(?m)^- Changed lines: 2 in 1 files")

    def test_not_inlined_files_are_counted(self):
        (self.repo / "bundle.js").write_text("x" * 100000 + "\n")
        sh(self.repo, "git", "add", "bundle.js")
        sh(self.repo, "git", "commit", "-q", "-m", "bundle")
        _, text = self.pack()
        self.assertRegex(text, r"(?m)^- Files not inlined: 1\b")


class RunTimeoutTest(unittest.TestCase):
    """A command that times out leaves no process behind."""

    def test_timeout_ends_every_process_of_the_command(self):
        import importlib.util
        import time
        spec = importlib.util.spec_from_file_location("evidence_t", str(SCRIPT))
        mod = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(SCRIPT.parent))
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(mod, "TIMEOUT", 1):
            rc, out = mod.run("sleep 60 & echo $! > child.pid; wait", d)
            pid = int(Path(d, "child.pid").read_text().strip())
        self.assertEqual(rc, 124, out)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(mod, "TIMEOUT", 1):
            start = time.time()
            rc2, _ = mod.run("python3 -c 'import os, time; os.setsid(); time.sleep(30)' & "
                             "sleep 60", d)
        self.assertEqual(rc2, 124)
        self.assertLess(time.time() - start, 20, "run waited for the escaped child")
        # a check prd.py verify started (its own session) ends with the timed-out verify
        with tempfile.TemporaryDirectory() as d, mock.patch.object(mod, "TIMEOUT", 2):
            sh(d, "git", "init", "-q")
            check = '{"id": "AC1", "ac": "a", "timeout_s": 100, "cmd": "sleep 60 & echo $! > nested.pid; wait"}'
            text = PRD.replace(PRD[PRD.index('{"checks"'):PRD.index("]}") + 2],
                               '{"checks": [%s]}' % check)
            Path(d, "001_t.md").write_text(text)
            rc3, out3 = mod.run("%s %s verify 001_t.md --root %s" % (
                sys.executable, SCRIPT.parent / "prd.py", d), d)
            time.sleep(0.5)
            nested = int(Path(d, "nested.pid").read_text().strip())
        self.assertEqual(rc3, 124, out3)
        with self.assertRaises(ProcessLookupError, msg="verify's check outlived the timeout"):
            os.kill(nested, 0)
        time.sleep(0.5)
        with self.assertRaises(ProcessLookupError, msg="the command's child outlived it"):
            os.kill(pid, 0)


if __name__ == "__main__":
    unittest.main()
