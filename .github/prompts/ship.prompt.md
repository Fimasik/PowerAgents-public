---
name: ship
description: Ship features and fix bugs - pointer to the current /ship flow and the prd-execution contour.
agent: agent
argument-hint: PRD path, bug-list path, or bug description; --quick = minimal quality pass, --auto = skip GATE 2 on PROCEED
---

# /ship

The flow is defined once. Read and follow, in this order:

1. [`.claude/commands/ship.md`](../../.claude/commands/ship.md) — input modes, flags, GATE 1, quality phase, GATE 2, commit.
2. [`.claude/skills/prd-execution/SKILL.md`](../../.claude/skills/prd-execution/SKILL.md) — the execution contour it runs.

If a tool named there is not available here (subagents, plugin skills), do that step yourself and say so.

In a project without git, build or tests: run no such commands, keep a list of every file you create or modify, and verify by reading and tracing. Warn at GATE 1 that there is no undo. Both gates still stop and wait for the user.
