"""Contract of scripts/skill_budget.py: skill descriptions are triggers on a budget."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skill_budget.py"


def pad(prefix, length):
    return prefix + "x" * (length - len(prefix))


class SkillBudgetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def skill(self, name, description="Use when the user asks for it."):
        self.write(
            ".claude/skills/%s/SKILL.md" % name,
            "---\nname: %s\ndescription: %s\n---\n\n# Body\nline\n" % (name, description),
        )

    def run_budget(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.root)] + list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )

    def row(self, result, name):
        return next(l for l in result.stdout.splitlines() if l.startswith(name + " "))

    def test_trigger_first_descriptions_pass(self):
        self.skill("alpha", "Use when the user asks for alpha.")
        self.skill("beta", "Use whenever the user asks for beta.")
        result = self.run_budget()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_contents_first_description_fails(self):
        self.skill("alpha", "Methodology for alpha. Use when needed.")
        result = self.run_budget()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("alpha: description is not trigger-first", result.stdout)

    def test_over_character_limit_fails(self):
        self.skill("alpha", pad("Use when ", 101))
        self.assertEqual(self.run_budget("--max-chars", "101").returncode, 0)
        result = self.run_budget("--max-chars", "100")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("alpha: description is 101 characters", result.stdout)

    def test_length_counts_characters_not_bytes(self):
        self.skill("alpha", "Use when «готово»")
        result = self.run_budget("--max-chars", "17")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_average_over_limit_fails(self):
        self.skill("alpha", pad("Use when ", 200))
        self.skill("beta", pad("Use when ", 100))
        result = self.run_budget("--max-avg", "149")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("average description length", result.stdout)

    def test_adding_a_skill_does_not_break_a_passing_tree(self):
        self.skill("alpha", pad("Use when ", 100))
        self.assertEqual(self.run_budget("--max-avg", "120").returncode, 0)
        self.skill("beta", pad("Use when ", 100))
        result = self.run_budget("--max-avg", "120")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_skill_without_frontmatter_is_reported_not_a_crash(self):
        self.skill("alpha")
        self.write(".claude/skills/broken/SKILL.md", "# No frontmatter\n")
        result = self.run_budget()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("broken: no frontmatter description", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_loaders_are_found_in_commands_and_agents(self):
        self.skill("alpha")
        self.write(".claude/skills/alpha/references/one.md", "one\n")
        self.write(".claude/commands/go.md", "Load the `alpha` skill.\n")
        self.write(
            ".claude/agents/research/scout.md",
            "---\nname: scout\nskills:\n  - alpha\n---\nbody\n",
        )
        result = self.run_budget()
        row = self.row(result, "alpha")
        self.assertIn("commands: go", row)
        self.assertIn("agents: scout", row)
        self.assertEqual(row.split()[3], "1", row)  # reference files

    def test_plain_english_word_is_not_a_loader(self):
        self.skill("verification")
        self.write(".claude/commands/go.md", "Run an independent verification.\n")
        result = self.run_budget()
        self.assertIn("commands: -", self.row(result, "verification"))

    def test_tree_without_skills_fails(self):
        self.assertEqual(self.run_budget().returncode, 1)


if __name__ == "__main__":
    unittest.main()
