---
name: pizdej
description: Evidence-based completion check - pointer to the current /pizdej flow and the verification skill.
agent: agent
argument-hint: what to verify (a diff, a PRD, a research file, a claim)
---

# /pizdej

The protocol is defined once. Read and follow, in this order:

1. [`.claude/commands/pizdej.md`](../../.claude/commands/pizdej.md) — steps, lenses, the report.
2. [`.claude/skills/verification/SKILL.md`](../../.claude/skills/verification/SKILL.md) — the verification protocol (Evidence Gate, verdicts).

If a tool named there is not available here (subagents, plugin skills), do that step yourself and say so.

In a project without git, build or tests: run none of them, list every file you touched, and verify by reading and tracing.
