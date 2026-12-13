"""Executor profiles and skill resolution of tools/pa/wave.py (PRD-030)."""
import json
import os
import sys
import unittest
from pathlib import Path

from test_wave import WaveCase, prd_text

PROFILES = Path(__file__).resolve().parent.parent / "profiles"
SETTINGS = ".claude/settings.local.json"
HARD = ["Bash(git add -A:*)", "Bash(git add .:*)", "Bash(git add -u:*)",
        "Bash(git push --force:*)", "Bash(git reset --hard:*)",
        "Bash(git commit --no-verify:*)", "Bash(git commit -n:*)"]
PUSH = "Bash(git push:*)"

# Stands in for the `claude` binary: a smaller first request when the profile is in place.
FAKE_CLAUDE = """#!%s
import json, os, sys
if os.environ.get("FAKE_FAIL"):
    sys.exit(1)
size = 100 if os.path.exists(".claude/settings.local.json") else 500
with open(os.environ["FAKE_LOG"], "a") as fh:
    fh.write(json.dumps({"cwd": os.getcwd(), "argv": sys.argv[1:], "size": size}) + "\\n")
usage = {"input_tokens": 2, "cache_read_input_tokens": size, "cache_creation_input_tokens": 1000}
print(json.dumps({"type": "system", "subtype": "init"}))
print(json.dumps({"type": "assistant", "message": {"usage": usage}}))
""" % sys.executable


def profile(name):
    return json.loads((PROFILES / (name + ".json")).read_text(encoding="utf-8"))


class Files(unittest.TestCase):
    def test_each_profile_is_valid_json_with_the_hard_prohibitions(self):
        for name in ("lean", "minimal", "full"):
            deny = profile(name)["permissions"]["deny"]
            self.assertEqual([r for r in HARD if r not in deny], [], name)

    def test_no_profile_denies_tool_search(self):
        for path in PROFILES.glob("*.json"):
            self.assertNotIn("ToolSearch", profile(path.stem)["permissions"]["deny"], path.name)

    def test_minimal_is_lean_plus_skill(self):
        lean, minimal = profile("lean"), profile("minimal")
        self.assertNotIn("Skill", lean["permissions"]["deny"])
        self.assertEqual(sorted(minimal["permissions"]["deny"]),
                         sorted(lean["permissions"]["deny"] + ["Skill"]))
        self.assertEqual(minimal["env"], lean["env"])
        self.assertEqual(lean["env"]["CLAUDE_CODE_DISABLE_ADVISOR_TOOL"], "1")

    def test_single_task_profiles_keep_claude_ai_connectors(self):
        # owner decision 6 (2026-12-09): executors keep the owner's claude.ai connectors
        self.assertFalse(profile("lean").get("disableClaudeAiConnectors"))
        self.assertFalse(profile("minimal").get("disableClaudeAiConnectors"))
        self.assertNotIn("disableClaudeAiConnectors", profile("full"))

    def test_full_keeps_the_advisor_and_agents(self):
        full = profile("full")
        self.assertNotIn("CLAUDE_CODE_DISABLE_ADVISOR_TOOL", full.get("env", {}))
        self.assertEqual(sorted(full["permissions"]["deny"]),
                         sorted(["Artifact", "Workflow", "ScheduleWakeup"] + HARD))


class ProfileCase(WaveCase):
    def setUp(self):
        super().setUp()
        self.home = self.root.parent / "home"
        self.home.mkdir()

    def wave(self, *args, env=None):
        """No user-scope skills, plugin root or global git ignore of this machine."""
        sandbox = {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config"),
                   "CLAUDE_PLUGIN_ROOT": ""}
        sandbox.update(env or {})
        return super().wave(*args, env=sandbox)

    def prd(self, num=30, skills=None):
        text = prd_text(num)
        if skills:
            text = text.replace("class: M", "class: M\nskills: %s" % skills)
        (self.root / "product/prd" / ("%03d_task.md" % num)).write_text(text)

    def main_settings(self, data):
        path = self.root / SETTINGS
        path.parent.mkdir(exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data))

    def skill(self, base, name):
        path = Path(base) / name / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("skill %s\n" % name)
        return str(path)

    def tick(self):
        r = self.wave("tick")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def start(self, skills=None):
        self.prd(skills=skills)
        self.commit()
        return self.tick()

    def worktree(self):
        return self.root / ".claude/worktrees/030"

    def written(self):
        return json.loads((self.worktree() / SETTINGS).read_text())

    def prompt(self):
        return Path(self.spawns()[-1]["prompt_file"]).read_text()

    def assert_refused(self, out, word):
        self.assertEqual(self.spawns(), [])
        notes = self.events("note")
        self.assertEqual(len(notes), 1, out.stdout)
        self.assertIn(word, notes[0]["reason"])
        self.assertNotIn("\n", notes[0]["reason"])
        self.assertFalse(self.worktree().exists())
        self.assertEqual(self.launched_ids(), [])


class Settings(ProfileCase):
    def test_launch_writes_the_profile_into_the_worktree(self):
        self.start()
        self.assertEqual(self.written()["env"], profile("lean")["env"])
        self.assertNotIn("disableClaudeAiConnectors", self.written())
        self.assertLessEqual(set(profile("lean")["permissions"]["deny"]),
                             set(self.written()["permissions"]["deny"]))

    def test_merge_keeps_allow_and_other_keys_of_the_main_checkout(self):
        self.main_settings({"permissions": {"allow": ["Bash(ls:*)"], "ask": ["WebFetch"]},
                            "outputStyle": "x"})
        self.start()
        self.assertEqual(self.written()["permissions"]["allow"], ["Bash(ls:*)"])
        self.assertEqual(self.written()["permissions"]["ask"], ["WebFetch"])
        self.assertEqual(self.written()["outputStyle"], "x")

    def test_merge_unites_deny_without_duplicates(self):
        self.main_settings({"permissions": {"deny": ["WebFetch", "Artifact"]}})
        self.start()
        deny = self.written()["permissions"]["deny"]
        self.assertIn("WebFetch", deny)
        self.assertEqual(deny.count("Artifact"), 1)

    def test_profile_env_wins_over_the_main_checkout(self):
        self.main_settings({"env": {"CLAUDE_CODE_DISABLE_ADVISOR_TOOL": "0", "KEEP": "1"}})
        self.start()
        self.assertEqual(self.written()["env"],
                         {"CLAUDE_CODE_DISABLE_ADVISOR_TOOL": "1", "KEEP": "1"})

    def test_ff_landing_denies_push(self):
        self.start()
        self.assertIn(PUSH, self.written()["permissions"]["deny"])

    def test_pr_landing_does_not_deny_push(self):
        self.config["landing"]["mode"] = "pr"
        self.write_config()
        self.start()
        self.assertNotIn(PUSH, self.written()["permissions"]["deny"])

    def test_profile_extra_from_config_is_applied(self):
        self.config["profile_extra"] = {"deny": ["Bash(make deploy:*)"], "env": {"X": "y"}}
        self.write_config()
        self.start()
        self.assertIn("Bash(make deploy:*)", self.written()["permissions"]["deny"])
        self.assertEqual(self.written()["env"]["X"], "y")

    def test_a_malformed_profile_extra_refuses_the_launch(self):
        self.config["profile_extra"] = ["Bash(make deploy:*)"]
        self.write_config()
        self.assert_refused(self.start(), "profile_extra")

    def test_tracked_settings_file_refuses_the_launch(self):
        self.main_settings({"outputStyle": "tracked"})
        self.git("add", "-f", SETTINGS)
        out = self.start()
        self.assert_refused(out, "tracked")

    def test_unreadable_main_settings_refuse_the_launch(self):
        self.prd()
        self.commit()
        self.main_settings("{not json")
        self.assert_refused(self.tick(), SETTINGS)

    def test_relaunch_restores_the_profile(self):
        self.start()
        (self.worktree() / SETTINGS).write_text("{}")
        self.set_fake_state({self.spawns()[-1]["session"]: "failed"})
        r = self.wave("relaunch", "30")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Artifact", self.written()["permissions"]["deny"])

    def test_landed_worktree_is_removed_without_a_global_ignore(self):
        self.start()
        self.land(30)
        self.set_fake_state({self.spawns()[-1]["session"]: "idle"})
        self.tick()
        self.assertFalse(self.worktree().exists())


class Skills(ProfileCase):
    def test_frontmatter_skills_are_rendered_as_file_paths(self):
        self.skill(self.root / ".claude/skills", "alpha")
        self.start(skills="[alpha]")
        # the session's own copy, absolute, rules first
        expected = "Read these files first: %s, %s." % (
            self.worktree() / "rules.md", self.worktree() / ".claude/skills/alpha/SKILL.md")
        self.assertIn(expected, self.prompt())
        self.assertIn("minimal", self.prompt())

    def test_a_skill_only_under_skill_roots_resolves_to_that_path(self):
        found = self.skill(self.root.parent / "shared", "beta")
        self.config["skill_roots"] = [str(self.root.parent / "shared")]
        self.write_config()
        self.start(skills="[beta]")
        self.assertIn(found, self.prompt())

    def test_executor_rules_given_as_a_name_resolves(self):
        found = self.skill(self.home / ".claude/skills", "my-rules")
        self.config["executor_rules"] = "my-rules"
        self.write_config()
        self.start()
        self.assertIn(found, self.prompt())

    def test_nested_user_skills_and_the_plugin_root_resolve(self):
        nested = self.skill(self.home / ".claude/skills/pack", "gamma")
        plugin = self.root.parent / "plugin"
        shipped = self.skill(plugin / ".claude/skills", "delta")
        self.prd(skills="[gamma, delta]")
        self.commit()
        r = self.wave("tick", env={"CLAUDE_PLUGIN_ROOT": str(plugin)})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(nested, self.prompt())
        self.assertIn(shipped, self.prompt())

    def test_an_unresolvable_skill_refuses_the_launch(self):
        out = self.start(skills="[nowhere]")
        self.assert_refused(out, "nowhere")
        self.assertEqual([e["prd"] for e in self.events("held")], [30])

    def test_unconfigured_rules_never_launch_a_session_without_them(self):
        del self.config["executor_rules"]
        self.write_config()
        self.assert_refused(self.start(), "prd-execution")


class ProfileCheck(ProfileCase):
    def check(self, *args, **extra):
        bin_dir = self.root.parent / "bin"
        bin_dir.mkdir(exist_ok=True)
        fake = bin_dir / "claude"
        fake.write_text(FAKE_CLAUDE)
        fake.chmod(0o755)
        self.log = self.root.parent / "claude.log"
        env = {"PATH": "%s%s%s" % (bin_dir, os.pathsep, os.environ["PATH"]),
               "FAKE_LOG": str(self.log)}
        env.update(extra)
        return self.wave("profile-check", *args, env=env)

    def test_measures_with_and_without_the_profile_in_a_launch_like_worktree(self):
        self.commit()
        r = self.check("--profile", "minimal")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(r.stdout.split("\n")[:2]), ["minimal 1102", "none 1502"])
        calls = [json.loads(l) for l in self.log.read_text().splitlines()]
        for call in calls:
            self.assertEqual(Path(call["cwd"]).parent, self.root / ".claude/worktrees")
            self.assertIn("claude-sonnet-5-5", call["argv"])
        self.assertEqual(self.git("worktree", "list").count("\n"), 1)

    def test_unknown_profile_or_failed_request_prints_no_number(self):
        self.commit()
        for r in (self.check("--profile", "nope"), self.check(FAKE_FAIL="1")):
            self.assertNotEqual(r.returncode, 0)
            self.assertNotIn("lean", r.stdout)
            self.assertNotIn("nope", r.stdout)
        self.assertEqual(self.git("worktree", "list").count("\n"), 1)


if __name__ == "__main__":
    unittest.main()
