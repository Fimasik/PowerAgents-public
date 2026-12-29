"""Contract tests for tools/pa/prd.py."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "prd.py"
FIXTURES = HERE / "fixtures"

sys.path.insert(0, str(HERE.parent))
import prd  # noqa: E402

CHECKS = (
    '```json\n'
    '{"checks": [\n'
    ' {"id": "AC1", "ac": "GIVEN x WHEN y THEN z", "cmd": "true"},\n'
    ' {"id": "G1", "kind": "guard", "ac": "stays green", "cmd": "true"}\n'
    ']}\n'
    '```\n'
)


def clean_env():
    """Environment without git hook variables, so temp repos stay isolated."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT)] + [str(a) for a in args],
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        universal_newlines=True,
        env=clean_env(),
    )


def prd_text(num, status="ready", needs="[]", checks=CHECKS, drop=None, **over):
    fields = {
        "id": "PRD-%03d" % num,
        "status": status,
        "class": "S",
        "type": "tooling",
        "risk": "low",
        "needs": needs,
        "fixes": "[]",
        "touch": "[README.md]",
        "created": "2026-12-08",
    }
    fields.update(over)
    if drop:
        fields.pop(drop)
    front = "".join("%s: %s\n" % (k, v) for k, v in fields.items())
    return "---\n%s---\n\n# PRD %d\n\n## Checks\n%s" % (front, num, checks)


def write(directory, name, text):
    path = Path(directory) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(str(self.tmp), ignore_errors=True)


class NextIdTest(TempDirTest):
    def test_empty_dir_gives_001(self):
        result = run("next-id", "--dir", self.tmp)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(result.stdout.strip(), "001")

    def test_ignores_non_numeric_names(self):
        write(self.tmp, "007_seven.md", prd_text(7))
        write(self.tmp, "2026-03-26_dated-plan.md", "x")
        write(self.tmp, "999-not-a-prd.md", "x")
        write(self.tmp, "WATCH-EPIC.md", "x")
        result = run("next-id", "--dir", self.tmp)
        self.assertEqual(result.stdout.strip(), "008")


class ListTest(TempDirTest):
    def test_json_lists_frontmatter(self):
        write(self.tmp, "025_a.md", prd_text(25))
        write(self.tmp, "026_b.md", prd_text(26, needs="[25]"))
        result = run("list", "--dir", self.tmp, "--json")
        self.assertEqual(result.returncode, 0, result.stdout)
        rows = json.loads(result.stdout)
        self.assertEqual([r["id"] for r in rows], ["PRD-025", "PRD-026"])
        self.assertEqual(rows[1]["needs"], [25])
        self.assertEqual(rows[1]["touch"], ["README.md"])


class PrdDirConfigTest(TempDirTest):
    """prd_dir from .poweragents/config.json is the default --dir (PRD-042)."""

    def config(self, text):
        write(self.tmp, ".poweragents/config.json", text)

    def test_prd_dir_from_config_is_read_by_next_id_and_list(self):
        self.config('{"prd_dir": "docs/prd"}')
        write(self.tmp / "docs/prd", "007_a.md", prd_text(7))
        self.assertEqual(run("next-id", cwd=self.tmp).stdout.strip(), "008")
        rows = json.loads(run("list", "--json", cwd=self.tmp).stdout)
        self.assertEqual([r["file"] for r in rows], ["007_a.md"])
        self.assertEqual(run("list", cwd=self.tmp).stdout.split("\t")[-1].strip(), "007_a.md")

    def test_prd_dir_explicit_dir_wins_over_config(self):
        self.config('{"prd_dir": "docs/prd"}')
        write(self.tmp / "docs/prd", "007_a.md", prd_text(7))
        write(self.tmp / "other", "002_b.md", prd_text(2))
        self.assertEqual(run("next-id", "--dir", "other", cwd=self.tmp).stdout.strip(), "003")

    def test_prd_dir_bad_config_falls_back_to_default(self):
        write(self.tmp / "product/prd", "004_a.md", prd_text(4))
        write(self.tmp / "docs/prd", "009_a.md", prd_text(9))
        for text in ("{bad", '{"prd_dir": 5}', '{"prd_dir": "/abs/prd"}', "[]"):
            self.config(text)
            result = run("next-id", cwd=self.tmp)
            self.assertEqual(result.stdout.strip(), "005", text + ": " + result.stdout)

    def test_prd_dir_read_at_git_top_level(self):
        subprocess.run(["git", "init", "-q"], cwd=str(self.tmp), check=True, env=clean_env())
        self.config('{"prd_dir": "docs/prd/"}')
        write(self.tmp / "docs/prd", "003_a.md", prd_text(3))
        sub = self.tmp / "src"
        sub.mkdir()
        self.assertEqual(run("next-id", cwd=sub).stdout.strip(), "004")


class LintTest(TempDirTest):
    def lint_one(self, name, text):
        path = write(self.tmp, name, text)
        return run("lint", path)

    def test_accepts_valid_file(self):
        result = self.lint_one("025_valid.md", prd_text(25))
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_rejects_missing_key(self):
        result = self.lint_one("025_x.md", prd_text(25, drop="touch"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("touch", result.stdout)

    def test_rejects_bad_enum(self):
        result = self.lint_one("025_x.md", prd_text(25, status="done"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("status", result.stdout)

    def test_rejects_id_not_matching_filename(self):
        result = self.lint_one("025_x.md", prd_text(26))
        self.assertEqual(result.returncode, 1)
        self.assertIn("id", result.stdout)

    def test_rejects_letter_suffix(self):
        result = self.lint_one("025b_x.md", prd_text(25))
        self.assertEqual(result.returncode, 1)
        self.assertIn("filename", result.stdout)

    def test_rejects_duplicate_id_in_dir(self):
        write(self.tmp, "025_a.md", prd_text(25))
        write(self.tmp, "025_b.md", prd_text(25))
        result = run("lint", "--dir", self.tmp, "--since", "25")
        self.assertEqual(result.returncode, 1)
        self.assertIn("duplicate", result.stdout)

    def test_rejects_gap_in_ids(self):
        write(self.tmp, "025_a.md", prd_text(25))
        write(self.tmp, "027_c.md", prd_text(27))
        result = run("lint", "--dir", self.tmp, "--since", "25")
        self.assertEqual(result.returncode, 1)
        self.assertIn("gap", result.stdout)

    def test_dir_mode_accepts_consecutive_ids(self):
        write(self.tmp, "024_legacy.md", "---\nid: PRD-024\nsize: {files: 1}\n---\n")
        write(self.tmp, "025_a.md", prd_text(25))
        write(self.tmp, "026_b.md", prd_text(26, needs="[25]"))
        result = run("lint", "--dir", self.tmp, "--since", "25")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_rejects_unknown_needs(self):
        result = self.lint_one("025_x.md", prd_text(25, needs="[99]"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("99", result.stdout)

    def test_rejects_invalid_json_block(self):
        bad = '```json\n{"checks": [ {"id": "AC1",, } ]}\n```\n'
        result = self.lint_one("025_x.md", prd_text(25, checks=bad))
        self.assertEqual(result.returncode, 1)
        self.assertIn("JSON", result.stdout)

    def test_rejects_missing_checks_block(self):
        result = self.lint_one("025_x.md", prd_text(25, checks="no block\n"))
        self.assertEqual(result.returncode, 1)

    def test_rejects_duplicate_check_id(self):
        dup = ('```json\n{"checks": [{"id": "AC1", "ac": "a", "cmd": "true"},'
               ' {"id": "AC1", "ac": "b", "cmd": "true"}]}\n```\n')
        result = self.lint_one("025_x.md", prd_text(25, checks=dup))
        self.assertEqual(result.returncode, 1)
        self.assertIn("AC1", result.stdout)

    def test_rejects_check_without_cmd_or_manual(self):
        bare = '```json\n{"checks": [{"id": "AC1", "ac": "a"}]}\n```\n'
        result = self.lint_one("025_x.md", prd_text(25, checks=bare))
        self.assertEqual(result.returncode, 1)
        self.assertIn("AC1", result.stdout)

    def test_rejects_bad_kind(self):
        odd = '```json\n{"checks": [{"id": "AC1", "kind": "old", "cmd": "true"}]}\n```\n'
        result = self.lint_one("025_x.md", prd_text(25, checks=odd))
        self.assertEqual(result.returncode, 1)
        self.assertIn("kind", result.stdout)

    def test_skips_legacy_ids_below_25(self):
        path = write(self.tmp, "012_old.md", "---\nid: PRD-012\nsize: {files: 1}\n---\n")
        result = run("lint", path, "--since", "25")
        self.assertEqual(result.returncode, 0, result.stdout)


class CheckTimeout(TempDirTest):
    """The check timeout: per-check key, then config, then 300 s (PRD-051)."""

    def setUp(self):
        super().setUp()
        subprocess.run(["git", "init", "-q"], cwd=str(self.tmp), check=True, env=clean_env())

    def config(self, value):
        write(self.tmp, ".poweragents/config.json", json.dumps({"verify": {"timeout_s": value}}))

    def prd(self, sleep, **keys):
        check = dict({"id": "AC1", "ac": "a", "cmd": "sleep %s" % sleep}, **keys)
        block = "```json\n%s\n```\n" % json.dumps({"checks": [check]})
        return write(self.tmp, "025_t.md", prd_text(25, checks=block))

    def verify(self, path):
        return run("verify", path, "--root", self.tmp, "--verbose")

    def test_timeout_ends_every_process_of_the_check(self):
        check = {"id": "AC1", "ac": "a", "timeout_s": 1,
                 "cmd": "sleep 60 & echo $! > child.pid; wait"}
        block = "```json\n%s\n```\n" % json.dumps({"checks": [check]})
        path = write(self.tmp, "025_t.md", prd_text(25, checks=block))
        result = self.verify(path)
        self.assertEqual(result.returncode, 1, result.stdout)
        pid = int((self.tmp / "child.pid").read_text().strip())
        time.sleep(0.5)
        with self.assertRaises(ProcessLookupError, msg="the check's child outlived it"):
            os.kill(pid, 0)

    def test_timeout_returns_when_a_child_left_the_group_holding_the_pipe(self):
        escape = ("python3 -c 'import os, time; os.setsid(); time.sleep(30)' & "
                  "sleep 60")
        check = {"id": "AC1", "ac": "a", "timeout_s": 1, "cmd": escape}
        block = "```json\n%s\n```\n" % json.dumps({"checks": [check]})
        path = write(self.tmp, "025_t.md", prd_text(25, checks=block))
        start = time.time()
        result = self.verify(path)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertLess(time.time() - start, 20, "verify waited for the escaped child")

    def test_timeout_is_named_without_verbose(self):
        result = run("verify", self.prd(3, timeout_s=1), "--root", self.tmp)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("AC1=FAIL", result.stdout)
        self.assertIn("timeout after 1 s (check)", result.stdout)

    def test_default_300_without_config(self):
        self.assertEqual(prd.check_timeout({}, prd.config_timeout(self.tmp)[0]),
                         (300, "default"))
        result = self.verify(self.prd(1))
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("warning", result.stdout)

    def test_config_timeout_applies(self):
        self.config(1)
        result = self.verify(self.prd(3))
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("timeout after 1 s", result.stdout)

    def test_config_read_at_git_top_of_root(self):
        self.config(7)
        sub = self.tmp / "src"
        sub.mkdir()
        self.assertEqual(prd.config_timeout(sub), (7, None))

    def test_per_check_timeout_wins(self):
        self.config(1)
        result = self.verify(self.prd(2, timeout_s=10))
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_bad_timeout_is_lint_error(self):
        for bad in (0, 3601, "5", 1.5, True, None):
            result = run("lint", self.prd(0, timeout_s=bad), cwd=self.tmp)
            self.assertEqual(result.returncode, 1, "%r: %s" % (bad, result.stdout))
            self.assertIn("check AC1: timeout_s", result.stdout)
        for good in (1, 3600):
            result = run("lint", self.prd(0, timeout_s=good), cwd=self.tmp)
            self.assertEqual(result.returncode, 0, result.stdout)
        self.config("soon")
        result = run("lint", self.prd(0), cwd=self.tmp)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("verify.timeout_s", result.stdout)

    def test_bad_timeout_falls_back_with_warning(self):
        self.config(1)
        result = self.verify(self.prd(3, timeout_s=0))
        self.assertIn("warning: check AC1: timeout_s", result.stdout)
        self.assertIn("timeout after 1 s (config)", result.stdout)
        self.config(9999)
        result = self.verify(self.prd(0))
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("warning: .poweragents/config.json: verify.timeout_s", result.stdout)

    def test_timeout_message_names_source(self):
        self.config(1)
        self.assertIn("timeout after 1 s (config)", self.verify(self.prd(3)).stdout)
        self.config(100)
        self.assertIn("timeout after 1 s (check)",
                      self.verify(self.prd(3, timeout_s=1)).stdout)


class VerifyTest(TempDirTest):
    def test_passes_pass_fixture(self):
        result = run("verify", FIXTURES / "pass.md")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("AC1=PASS", result.stdout)

    def test_fails_fail_fixture(self):
        result = run("verify", FIXTURES / "fail.md")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("AC1=FAIL", result.stdout)

    def test_red_passes_fail_fixture(self):
        result = run("verify", FIXTURES / "fail.md", "--red")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_red_fails_when_guard_is_red(self):
        text = (FIXTURES / "fail.md").read_text(encoding="utf-8")
        text = text.replace('"kind": "guard", "ac": "the shell works", "cmd": "true"',
                            '"kind": "guard", "ac": "the shell works", "cmd": "false"')
        path = write(self.tmp, "fail_guard.md", text)
        result = run("verify", path, "--red")
        self.assertEqual(result.returncode, 1, result.stdout)

    def test_red_fails_when_new_check_already_passes(self):
        result = run("verify", FIXTURES / "pass.md", "--red")
        self.assertEqual(result.returncode, 1, result.stdout)

    def test_skip_guards_never_runs_a_guard(self):
        marker = self.tmp / "ran"
        text = (FIXTURES / "fail.md").read_text(encoding="utf-8")
        text = text.replace('"kind": "guard", "ac": "the shell works", "cmd": "true"',
                            '"kind": "guard", "ac": "the shell works", "cmd": "touch %s; false"'
                            % marker)
        path = write(self.tmp, "fail_guard.md", text)
        result = run("verify", path, "--red", "--skip-guards")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("=SKIPPED", result.stdout)
        self.assertIn("AC1=FAIL", result.stdout)
        self.assertFalse(marker.exists())

    def test_skip_guards_still_needs_new_checks_red(self):
        result = run("verify", FIXTURES / "pass.md", "--red", "--skip-guards")
        self.assertEqual(result.returncode, 1, result.stdout)

    def test_skip_guards_is_refused_without_red(self):
        result = run("verify", FIXTURES / "pass.md", "--skip-guards")
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("--skip-guards", result.stdout)

    def test_manual_check_is_reported_not_run(self):
        marker = self.tmp / "ran"
        checks = ('```json\n{"checks": [{"id": "M1", "ac": "a", "manual": "look",'
                  ' "cmd": "touch %s"}]}\n```\n' % marker)
        path = write(self.tmp, "025_m.md", prd_text(25, checks=checks))
        result = run("verify", path)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("M1=MANUAL", result.stdout)
        self.assertFalse(marker.exists())

    def test_json_output_parses(self):
        result = run("verify", FIXTURES / "fail.md", "--json")
        data = json.loads(result.stdout)
        results = {c["id"]: c["result"] for c in data["checks"]}
        self.assertEqual(results, {"AC1": "FAIL", "M1": "MANUAL", "G1": "PASS"})
        self.assertFalse(data["ok"])

    def test_root_sets_working_directory(self):
        write(self.tmp, "here.txt", "x")
        checks = '```json\n{"checks": [{"id": "AC1", "ac": "a", "cmd": "test -f here.txt"}]}\n```\n'
        path = write(self.tmp, "sub/025_r.md", prd_text(25, checks=checks))
        result = run("verify", path, "--root", self.tmp)
        self.assertEqual(result.returncode, 0, result.stdout)


class StatusTest(TempDirTest):
    def status_of(self, path):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("status:"):
                return line.split(":", 1)[1].strip()
        return None

    def test_accepts_legal_move(self):
        path = write(self.tmp, "025_s.md", prd_text(25, status="ready"))
        result = run("status", path, "building")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.status_of(path), "building")

    def test_accepts_building_review_shipped(self):
        path = write(self.tmp, "025_s.md", prd_text(25, status="building"))
        self.assertEqual(run("status", path, "review").returncode, 0)
        self.assertEqual(run("status", path, "shipped").returncode, 0)
        self.assertEqual(self.status_of(path), "shipped")

    def test_rejects_shipped_to_ready(self):
        path = write(self.tmp, "025_s.md", prd_text(25, status="shipped"))
        result = run("status", path, "ready")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertEqual(self.status_of(path), "shipped")


class FreezeCheckTest(TempDirTest):
    PRD = "product/prd/025_frozen.md"

    def git(self, *args):
        subprocess.run(["git"] + list(args), cwd=str(self.tmp), check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=clean_env())

    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.git("config", "commit.gpgsign", "false")

    def commit(self, text, message="c"):
        write(self.tmp, self.PRD, text)
        self.git("add", self.PRD)
        self.git("commit", "-q", "--no-verify", "-m", message)

    def stage(self, text):
        write(self.tmp, self.PRD, text)
        self.git("add", self.PRD)
        return run("freeze-check", "--staged", cwd=self.tmp)

    def test_blocks_edit_to_shipped_prd(self):
        self.commit(prd_text(25, status="shipped"))
        result = self.stage(prd_text(25, status="shipped").replace("# PRD 25", "# Changed"))
        self.assertEqual(result.returncode, 1, result.stdout)

    def test_allows_commit_that_sets_shipped(self):
        self.commit(prd_text(25, status="building"))
        result = self.stage(prd_text(25, status="shipped"))
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_allows_new_file(self):
        self.commit(prd_text(25, status="shipped"))
        path = "product/prd/026_new.md"
        write(self.tmp, path, prd_text(26, status="draft"))
        self.git("add", path)
        result = run("freeze-check", "--staged", cwd=self.tmp)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_allows_after_ship_lines_at_end(self):
        shipped = prd_text(25, status="shipped")
        self.commit(shipped)
        result = self.stage(shipped + "\n## After ship\n- [2026-12-09: manual check done]\n")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_blocks_after_ship_lines_elsewhere(self):
        shipped = prd_text(25, status="shipped")
        self.commit(shipped)
        edited = shipped.replace(
            "## Checks", "## After ship\n- [2026-12-09: manual check done]\n\n## Checks")
        result = self.stage(edited)
        self.assertEqual(result.returncode, 1, result.stdout)


class FreezeCheckPrdDirTest(FreezeCheckTest):
    """freeze-check guards <prd_dir>/NNN_*.md (PRD-042)."""
    PRD = "docs/prd/025_frozen.md"

    def setUp(self):
        super().setUp()
        write(self.tmp, ".poweragents/config.json", '{"prd_dir": "./docs/prd/"}')

    def test_prd_dir_configured_blocks_edit_to_shipped_prd(self):
        self.commit(prd_text(25, status="shipped"))
        result = self.stage(prd_text(25, status="shipped").replace("# PRD 25", "# Changed"))
        self.assertEqual(result.returncode, 1, result.stdout)


class FreezeCheckDefaultDirTest(FreezeCheckTest):
    def test_prd_dir_default_still_blocks_product_prd(self):
        self.commit(prd_text(25, status="shipped"))
        result = self.stage(prd_text(25, status="shipped").replace("# PRD 25", "# Changed"))
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("product/prd/025_frozen.md", result.stdout)


if __name__ == "__main__":
    unittest.main()
