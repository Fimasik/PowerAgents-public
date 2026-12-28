"""Smoke tests for the scripts layer."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def run(*cmd):
    return subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        universal_newlines=True,
    )


class SmokeTest(unittest.TestCase):
    def test_dependency_validator_passes_on_this_repo(self):
        result = run(sys.executable, "scripts/validate_dependencies.py", "--errors-only")
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_runner_passes_on_empty_directory(self):
        with tempfile.TemporaryDirectory() as empty:
            result = run("bash", "scripts/run_tests.sh", "--dir", empty)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_runner_runs_every_module_and_shows_only_a_failing_one(self):
        ok = "import unittest\nclass T(unittest.TestCase):\n    def test(self):\n        print('quiet %s')\n"
        bad = ("import unittest\nclass T(unittest.TestCase):\n    def test(self):\n"
               "        self.fail('loud failure')\n")
        with tempfile.TemporaryDirectory() as d:
            for name in ("test_a", "test_b", "test_c"):
                Path(d, name + ".py").write_text(ok % name)
            result = run("bash", "scripts/run_tests.sh", "--dir", d)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertEqual(result.stdout.count("ok "), 3, result.stdout)
            self.assertNotIn("quiet", result.stdout)
            Path(d, "test_bad.py").write_text(bad)
            result = run("bash", "scripts/run_tests.sh", "--dir", d)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("loud failure", result.stdout)
        self.assertIn("FAIL ", result.stdout)
        self.assertNotIn("quiet", result.stdout)


if __name__ == "__main__":
    unittest.main()
