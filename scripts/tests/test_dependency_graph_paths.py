"""The dependency graph stores repo-relative posix paths, never absolute ones (PRD-041)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_dependencies import DependencyValidator  # noqa: E402


class DependencyGraphPathTests(unittest.TestCase):
    def test_artifact_paths_are_relative_posix(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cmd = base / ".claude" / "commands" / "hello.md"
            cmd.parent.mkdir(parents=True)
            cmd.write_text("---\ndescription: say hello\n---\n\nSay hello.\n")
            validator = DependencyValidator(base)
            validator.discover_artifacts()
            validator.extract_references()
            validator.compute_reverse_dependencies()
            graph = validator.to_json()
            paths = [a["path"] for a in graph["artifacts"].values()]
            self.assertEqual(paths, [".claude/commands/hello.md"])
            for p in paths:
                self.assertFalse(p.startswith("/"), p)
                self.assertNotIn("\\", p)


if __name__ == "__main__":
    unittest.main()
