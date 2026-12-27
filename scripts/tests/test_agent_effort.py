"""Every agent declares an explicit effort (scripts/validate_dependencies.py)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "validate_dependencies.py"


class AgentEffort(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / ".claude").mkdir()

    def agent(self, effort_line):
        path = self.root / ".claude/agents/x/a.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("---\nname: a\nmodel: sonnet\n%s---\nbody\n" % effort_line, encoding="utf-8")

    def validate(self):
        return subprocess.run([sys.executable, str(SCRIPT), "--errors-only"], cwd=str(self.root),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True)

    def test_agent_without_effort_fails(self):
        self.agent("")
        proc = self.validate()
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("effort", proc.stdout)
        # the pre-commit hook decides by this pattern
        self.assertRegex(proc.stdout, r"Errors.*[1-9]")

    def test_agent_with_unknown_effort_fails(self):
        for value in ("extreme", "High", "MEDIUM"):
            with self.subTest(value):
                self.agent("effort: %s\n" % value)
                proc = self.validate()
                self.assertEqual(proc.returncode, 1, proc.stdout)
                self.assertIn("effort", proc.stdout)

    def test_agent_with_valid_effort_passes(self):
        for value in ("low", "medium", "high", "xhigh", "max"):
            with self.subTest(value):
                self.agent("effort: %s\n" % value)
                proc = self.validate()
                self.assertEqual(proc.returncode, 0, proc.stdout)


if __name__ == "__main__":
    unittest.main()
