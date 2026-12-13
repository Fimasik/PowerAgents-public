"""Contract tests for tools/pa/init.py (PRD-036)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
SCRIPT = TOOLS / "init.py"
PROJECTS = HERE / "fixtures" / "projects"
RULES = "prd-execution"


def clean_env(home, **extra):
    """No git hook variables, no plugin root, an empty HOME: the machine is the test's."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("GIT_") and k != "CLAUDE_PLUGIN_ROOT"}
    env["HOME"] = str(home)
    env.update(extra)
    return env


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t"] + list(args),
                          cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          universal_newlines=True, env=clean_env(Path(cwd)))


def snapshot(root):
    """Every file under root (outside .git) with its bytes."""
    out = {}
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and ".git" not in p.relative_to(root).parts:
            out[str(p.relative_to(root))] = p.read_bytes()
    return out


class InitCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pa-init-test-"))
        self.home = self.tmp / "home"
        self.home.mkdir()

    def tearDown(self):
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def run_init(self, *args, cwd=None, env=None):
        return subprocess.run(
            [sys.executable, str(SCRIPT)] + [str(a) for a in args],
            cwd=str(cwd or self.tmp), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            universal_newlines=True, env=env or clean_env(self.home))

    def make_source(self, rules=True, name="src"):
        """A framework checkout: tools/pa without its tests, and the rules skill or not."""
        src = self.tmp / name
        shutil.copytree(str(TOOLS), str(src / "tools" / "pa"),
                        ignore=shutil.ignore_patterns("tests", "__pycache__", "VERSION"))
        if rules:
            skill = src / ".claude" / "skills" / RULES
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("---\nname: %s\ndescription: Use when x.\n---\n"
                                            % RULES)
        return src

    def make_project(self, fixture="empty", claude_md=True):
        proj = self.tmp / ("proj-" + fixture)
        shutil.copytree(str(PROJECTS / fixture), str(proj))
        if claude_md and not (proj / "CLAUDE.md").exists():
            (proj / "CLAUDE.md").write_text("# Project\n")
        git(proj, "init", "-q")
        git(proj, "add", ".")
        git(proj, "commit", "-qm", "init")
        return proj

    def detect(self, root):
        res = self.run_init("detect", "--root", root)
        self.assertEqual(res.returncode, 0, res.stdout)
        return json.loads(res.stdout)

    def apply(self, proj, src, *extra, expect=0):
        res = self.run_init("apply", "--root", proj, "--source", src, *extra)
        self.assertEqual(res.returncode, expect, res.stdout)
        return res

    def visible(self):
        """--answers for trace: visible (the .gitignore block); a new project defaults to local."""
        path = self.tmp / "answers-visible.json"
        path.write_text(json.dumps({"trace": "visible"}))
        return path

    def config(self, proj, name="config.json"):
        return json.loads((proj / ".poweragents" / name).read_text())


class DetectTest(InitCase):
    def test_node_test_script_with_package_manager_from_lock_file(self):
        d = self.detect(PROJECTS / "node")
        self.assertEqual(d["checks"]["test"]["cmd"], "pnpm run test")
        self.assertEqual(d["checks"]["test"]["from"], "package.json")
        self.assertEqual(d["checks"]["build"]["cmd"], "pnpm run build")
        self.assertIn("node", d["stack"])

    def test_swift_package_builds_and_tests_with_swift(self):
        d = self.detect(PROJECTS / "swift")
        self.assertEqual(d["checks"]["build"]["cmd"], "swift build")
        self.assertEqual(d["checks"]["test"]["cmd"], "swift test")
        self.assertEqual(d["checks"]["test"]["from"], "Package.swift")

    def test_python_uses_the_configured_test_runner(self):
        d = self.detect(PROJECTS / "python")
        self.assertEqual(d["checks"]["test"]["cmd"], "python3 -m pytest")
        self.assertEqual(d["checks"]["lint"]["cmd"], "ruff check .")

    def test_empty_tree_proposes_nothing_and_does_not_crash(self):
        d = self.detect(PROJECTS / "empty")
        self.assertEqual(d["checks"], {})
        self.assertEqual(d["stack"], [])
        self.assertIsNone(d["prd"]["dir"])
        self.assertEqual(d["skills"], [])

    def test_existing_project_reports_ids_old_format_tool_and_skills(self):
        d = self.detect(PROJECTS / "existing")
        self.assertEqual(d["prd"]["dir"], "product/prd")
        self.assertEqual(d["prd"]["max_id"], 47)
        self.assertEqual(d["prd"]["next_id"], 48)
        self.assertEqual(d["prd"]["old_format"], 3)
        self.assertIn("tools/wave.sh", d["own_wave_tool"])
        self.assertEqual(sorted(s["name"] for s in d["skills"]), ["alpha", "beta"])
        self.assertTrue(d["migration"], "old PRDs and the own tool come with steps")

    def test_claude_md_size_is_reported(self):
        d = self.detect(PROJECTS / "existing")
        self.assertEqual(d["claude_md"]["lines"], 3)
        self.assertGreater(d["claude_md"]["tokens"], 0)
        self.assertIsNone(self.detect(PROJECTS / "empty")["claude_md"])


class ApplyTest(InitCase):
    def test_writes_config_with_detected_checks(self):
        proj, src = self.make_project("node"), self.make_source()
        self.apply(proj, src)
        cfg = self.config(proj)
        self.assertEqual(cfg["checks"]["test"], "pnpm run test")
        self.assertEqual(cfg["prd_dir"], "product/prd")
        self.assertEqual(cfg["executor_rules"], RULES)
        self.assertIn("checks", cfg["_generated"])

    def test_second_run_changes_no_file(self):
        proj, src = self.make_project("node"), self.make_source()
        self.apply(proj, src)
        before = snapshot(proj)
        self.apply(proj, src)
        self.assertEqual(snapshot(proj), before)

    def test_existing_key_is_not_overwritten_and_new_keys_are_added(self):
        proj, src = self.make_project("node"), self.make_source()
        (proj / ".poweragents").mkdir()
        (proj / ".poweragents" / "config.json").write_text(json.dumps(
            {"checks": {"test": "make my-tests"}, "max_running": 1}))
        self.apply(proj, src)
        cfg = self.config(proj)
        self.assertEqual(cfg["checks"]["test"], "make my-tests")
        self.assertEqual(cfg["checks"]["build"], "pnpm run build")
        self.assertEqual(cfg["max_running"], 1)
        self.assertNotIn("max_running", cfg["_generated"])
        self.assertIn("landing", cfg["_generated"])

    def test_answers_file_sets_the_landing(self):
        proj, src = self.make_project("empty"), self.make_source()
        answers = self.tmp / "answers.json"
        answers.write_text(json.dumps({"landing": {"mode": "pr", "target": "develop"},
                                       "checks": {"test": "make test"}}))
        self.apply(proj, src, "--answers", answers)
        cfg = self.config(proj)
        self.assertEqual(cfg["landing"]["mode"], "pr")
        self.assertEqual(cfg["landing"]["target"], "develop")
        self.assertEqual(cfg["checks"]["test"], "make test")

    def test_tools_are_copied_with_a_version_stamp(self):
        proj, src = self.make_project("empty"), self.make_source()
        self.apply(proj, src)
        self.assertTrue((proj / "tools/pa/wave.py").is_file())
        self.assertTrue((proj / "tools/pa/init.py").is_file())
        self.assertFalse((proj / "tools/pa/tests").exists())
        stamp = (proj / "tools/pa/VERSION").read_text()
        self.assertIn("commit", stamp)
        self.assertRegex(stamp, r"date \d{4}-\d{2}-\d{2}")

    def test_gitignore_gains_the_two_lines_once(self):
        proj, src = self.make_project("empty"), self.make_source()
        (proj / ".gitignore").write_text("node_modules/\n")
        self.apply(proj, src, "--answers", self.visible())
        self.apply(proj, src, "--answers", self.visible())
        lines = (proj / ".gitignore").read_text().splitlines()
        self.assertEqual(lines[0], "node_modules/")
        for entry in (".poweragents/config.local.json", ".claude/settings.local.json"):
            self.assertEqual(lines.count(entry), 1, entry)

    def test_gitignore_has_worktree_dir_once(self):
        other = self.make_project("empty").rename(self.tmp / "proj-configured")
        proj, src = self.make_project("empty"), self.make_source()
        self.apply(proj, src, "--answers", self.visible())
        self.apply(proj, src, "--answers", self.visible())
        lines = (proj / ".gitignore").read_text().splitlines()
        self.assertEqual(lines.count(".claude/worktrees/"), 1)
        (other / ".poweragents").mkdir()
        (other / ".poweragents" / "config.json").write_text('{"worktree": {"dir": "./wt-x"}}')
        self.apply(other, src)
        self.apply(other, src)
        lines = (other / ".gitignore").read_text().splitlines()
        self.assertEqual(lines.count("wt-x/"), 1)
        self.assertNotIn(".claude/worktrees/", lines)

    def test_gitignore_worktree_dir_outside_repo_is_skipped(self):
        proj, src = self.make_project("empty"), self.make_source()
        (proj / ".poweragents").mkdir()
        (proj / ".poweragents" / "config.json").write_text('{"worktree": {"dir": "../wt"}}')
        self.apply(proj, src)
        text = (proj / ".gitignore").read_text()
        self.assertNotIn("wt/", text)

    def test_replay_is_not_copied_to_projects(self):
        proj, src = self.make_project("empty"), self.make_source()
        self.assertTrue((src / "tools/pa/replay.py").is_file())
        self.apply(proj, src)
        self.assertTrue((proj / "tools/pa/wave.py").is_file())
        self.assertFalse((proj / "tools/pa/replay.py").exists())
        res = self.run_init("check", "--root", proj, "--source", src)
        self.assertNotIn("replay", res.stdout)
        self.assertEqual(res.returncode, 0, res.stdout)


    def test_prd_directory_is_created_when_missing(self):
        proj, src = self.make_project("empty"), self.make_source()
        self.apply(proj, src)
        self.assertTrue((proj / "product/prd").is_dir())

    def test_skill_roots_go_to_the_local_config_and_resolve_the_rules(self):
        proj, src = self.make_project("empty"), self.make_source()
        self.apply(proj, src)
        roots = self.config(proj, "config.local.json")["skill_roots"]
        self.assertIn(str((src / ".claude/skills").resolve()), roots)
        self.assertTrue(any((Path(r) / RULES / "SKILL.md").is_file() for r in roots))
        self.assertNotIn("skill_roots", self.config(proj))

    def test_rules_skill_nowhere_exits_3_with_one_line(self):
        proj, src = self.make_project("empty"), self.make_source(rules=False)
        res = self.apply(proj, src, expect=3)
        self.assertEqual(len(res.stdout.strip().splitlines()), 1, res.stdout)
        self.assertIn(RULES, res.stdout)
        self.assertFalse((proj / ".poweragents/config.json").exists())

    def test_no_framework_source_exits_2_and_writes_nothing(self):
        proj = self.make_project("empty")
        before = snapshot(proj)
        res = self.run_init("apply", "--root", proj)
        self.assertEqual(res.returncode, 2, res.stdout)
        self.assertEqual(len(res.stdout.strip().splitlines()), 1, res.stdout)
        self.assertEqual(snapshot(proj), before)

    def test_source_is_found_through_the_sources_file(self):
        proj, src = self.make_project("empty"), self.make_source()
        (self.home / ".claude").mkdir()
        (self.home / ".claude/.sources.json").write_text(json.dumps(
            {"sources": [{"name": "PowerAgents", "path": str(src / ".claude"),
                          "enabled": True, "priority": 1}]}))
        res = self.run_init("apply", "--root", proj)
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertTrue((proj / "tools/pa/wave.py").is_file())

    def test_old_prds_and_own_tool_are_byte_identical(self):
        proj, src = self.make_project("existing"), self.make_source()
        before = snapshot(proj)
        self.apply(proj, src)
        after = snapshot(proj)
        for path, data in before.items():
            self.assertEqual(after.get(path), data, path)


class SkillsAndCheckTest(InitCase):
    def test_inventory_lists_both_skills_with_the_trigger_first_flag(self):
        proj = self.make_project("existing")
        res = self.run_init("skills", "--root", proj)
        self.assertEqual(res.returncode, 0, res.stdout)
        inv = json.loads((proj / ".poweragents/skills.json").read_text())
        skills = {s["name"]: s for s in inv["skills"]}
        self.assertEqual(sorted(skills), ["alpha", "beta"])
        self.assertTrue(skills["alpha"]["trigger_first"])
        self.assertFalse(skills["beta"]["trigger_first"])
        self.assertEqual(skills["alpha"]["path"], ".claude/skills/alpha/SKILL.md")
        self.assertEqual(skills["alpha"]["body_lines"], 2)
        self.assertIn("alpha work", skills["alpha"]["description"])

    def test_check_exits_0_right_after_apply(self):
        proj, src = self.make_project("node"), self.make_source()
        self.apply(proj, src)
        res = self.run_init("check", "--root", proj, "--source", src)
        self.assertEqual(res.returncode, 0, res.stdout)

    def test_check_names_a_new_skill_missing_from_the_inventory(self):
        proj, src = self.make_project("node"), self.make_source()
        self.apply(proj, src)
        skill = proj / ".claude/skills/gamma"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: gamma\ndescription: Use when g.\n---\n")
        res = self.run_init("check", "--root", proj, "--source", src)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("gamma", res.stdout)

    def test_check_reports_tools_older_than_the_source(self):
        proj, src = self.make_project("node"), self.make_source()
        self.apply(proj, src)
        with (src / "tools/pa/wave.py").open("a") as fh:
            fh.write("\n# newer\n")
        res = self.run_init("check", "--root", proj, "--source", src)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("wave.py", res.stdout)

    def test_check_reports_a_long_claude_md_and_a_description_not_trigger_first(self):
        proj, src = self.make_project("existing"), self.make_source()
        self.apply(proj, src)
        (proj / "CLAUDE.md").write_text("line\n" * 250)
        res = self.run_init("check", "--root", proj, "--source", src)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("CLAUDE.md", res.stdout)
        self.assertIn("beta", res.stdout)

    def test_check_reports_a_tracked_local_settings_file(self):
        proj, src = self.make_project("node"), self.make_source()
        self.apply(proj, src)
        (proj / ".claude").mkdir(exist_ok=True)
        (proj / ".claude/settings.local.json").write_text("{}\n")
        git(proj, "add", "-f", ".claude/settings.local.json")
        res = self.run_init("check", "--root", proj, "--source", src)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("settings.local.json", res.stdout)

    def test_refresh_updates_tools_and_inventory(self):
        proj, src = self.make_project("node"), self.make_source()
        self.apply(proj, src)
        with (src / "tools/pa/wave.py").open("a") as fh:
            fh.write("\n# newer\n")
        res = self.run_init("refresh", "--root", proj, "--source", src)
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertIn("# newer", (proj / "tools/pa/wave.py").read_text())


if __name__ == "__main__":
    unittest.main()
