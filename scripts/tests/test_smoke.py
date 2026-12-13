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


if __name__ == "__main__":
    unittest.main()
