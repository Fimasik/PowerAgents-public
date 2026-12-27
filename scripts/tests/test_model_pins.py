"""Model selection names families, never versions (scripts/validate_dependencies.py)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "validate_dependencies.py"


class ModelPins(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / ".claude").mkdir()

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def validate(self):
        return subprocess.run([sys.executable, str(SCRIPT), "--errors-only"], cwd=str(self.root),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True)

    def test_versioned_id_fails_in_every_selection_file(self):
        for rel, text in (
                (".poweragents/config.json", '{"models": {"opus": "claude-opus-5-5"}}'),
                ("tools/pa/config.example.json", '{"models": {"opus": "claude-opus-6"}}'),
                ("tools/pa/routing.json", '{"model": "claude-3-5-sonnet-20241022"}'),
                (".claude/agents/x/a.md", "---\nname: a\nmodel: claude-sonnet-5-6\n---\n")):
            with self.subTest(rel):
                self.write(rel, text)
                proc = self.validate()
                self.assertEqual(proc.returncode, 1, proc.stdout)
                self.assertIn("Model pinned to a version", proc.stdout)
                # the pre-commit hook decides by this pattern
                self.assertRegex(proc.stdout, r"Errors.*[1-9]")
                (self.root / rel).unlink()

    def test_family_names_and_the_price_table_pass(self):
        self.write("tools/pa/routing.json", '{"S": {"model": "sonnet"}}')
        self.write("tools/pa/prices.json", '{"models": {"claude-opus-5-6": {}}}')
        self.write(".claude/agents/x/a.md", "---\nname: a\nmodel: fable\neffort: high\n---\n")
        proc = self.validate()
        self.assertEqual(proc.returncode, 0, proc.stdout)


if __name__ == "__main__":
    unittest.main()
