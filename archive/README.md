# Archive
`2026-12_interview-and-job-graph/` — `/interview`, `/job-graph` and their agents
(`ajtbd-interviewer`, `persona-simulator`, `job-graph-analyst`), unchanged.

Why: the commands left no artifacts in `product/`, and every registered agent adds its
description to each session's prefix (PRD-038). Nothing here is discovered by Claude Code;
the `ajtbd-methodology` skill stays active because the archived agents depend on it.

## Restore

```bash
a=archive/2026-12_interview-and-job-graph
git mv $a/commands/interview.md $a/commands/job-graph.md .claude/commands/
git mv $a/agents/research/*.md .claude/agents/research/
```

Then add these lines to `agents` in `.claude-plugin/plugin.json`:

```json
"./.claude/agents/research/ajtbd-interviewer.md",
"./.claude/agents/research/persona-simulator.md",
"./.claude/agents/research/job-graph-analyst.md",
```

Start a new session and run `python3 scripts/validate_dependencies.py --errors-only`.
