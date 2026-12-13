# PowerAgents Scripts

Tooling for this repo only. Scripts that projects also need live in `tools/pa/` (copied by `/pa-init`).

## Index

| File | Purpose | Tests |
|------|---------|-------|
| `validate_dependencies.py` | Checks frontmatter references between commands, agents and skills; runs in pre-commit and rewrites `.claude/dependency-graph.json` | `tests/test_smoke.py` (smoke test) |
| `pre-commit-validate-dependencies.sh` | The pre-commit hook that calls the validator and, when `scripts/**/*.py` or `tools/pa/**` is staged, the test runner | via the validator's tests |
| `skill_budget.py` | Reports the size of every skill description and whether it starts with a trigger | `tests/test_skill_budget.py` |
| `blast_radius.py` | Which artifacts a change touches, by walking the dependency graph | none |
| `generate_dependency_diagram.py` | Mermaid diagram of the dependency graph | none |
| `analyze_claude_usage.py` (+ `claude_stats/`) | Statistics over `~/.claude/projects/` sessions: commands, agents, skills, tools, tokens | none |
| `publish.py` + `public-manifest.json` | Exports the public copy of the repo (see the README, "Publishing the public copy") | `tests/test_publish.py` |
| `run_tests.sh` | Runs all unittest suites plus the skill budget check | - |
| `replay-fixtures/` | Fixtures for replaying a PRD execution | used by `tools/pa/replay.py` |
| `hooks/` | Optional `PreToolUse` hook for worktree cleanup on `git push` (install steps in its README) | `tests/test_cleanup_hook.py` |

## Usage

```bash
cd scripts

python3 analyze_claude_usage.py --last-days 7      # usage report of the last week
python3 analyze_claude_usage.py --from-date 2026-12-01 --to-date 2026-12-15
python3 analyze_claude_usage.py --output-dir ~/Desktop/my-reports
```

The analyzer writes `claude_usage_report_*.json` (structured, for an AI to analyze) and
`claude_usage_report_*.md` (tables for a human). Pass the JSON to Claude and ask for
workflow improvements, unused features and token savings.

## Conventions

- Location: scripts that projects also need live in `tools/pa/`; tooling for this repo only lives in `scripts/`.
- Stdlib only, no third-party packages; Python 3.9+.
- A new script gets a `test_*.py` in `scripts/tests/` or `tools/pa/tests/`; the three scripts above without tests predate that rule.
- Run all suites with `bash scripts/run_tests.sh`, one directory with `--dir <path>`.
- The pre-commit hook runs them when `scripts/**/*.py` or `tools/pa/**` is staged.
