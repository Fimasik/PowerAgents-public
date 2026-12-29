# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

PowerAgents is a curated library of reusable AI agent prompts organized by business function. NOT a software application — a collection of prompt templates (markdown) invoked via Claude Code across projects. No build system, no deploy, tests only for scripts: changes are immediate, git is the change management.

## Architecture (four layers + SSOT)

- **Commands** = personal launchers (user-invocable entry points). Thin: parse args, dispatch, enforce gates. No methodology inside — they reference skills.
- **Agents** = context boundaries, not job titles. An agent exists only when isolation pays: noisy work (research), fresh-eyes verdict (evaluator), parallelism. Domain knowledge comes from `skills:` frontmatter, not from the agent prompt.
- **Skills** = knowledge, instructions, templates. Hub SKILL.md (lean) + `references/` files read on demand — never preload all references.
- **Scripts** = deterministic work. Anything repeatable and checkable without judgment (queue state, cost sums, PRD checks, file moves, evidence collection) is a script; a skill says when to run it. Stdlib Python ≥ 3.9, no third-party packages, every script has unittest coverage. Scripts that projects also need live in `tools/pa/` (the same path in every repo; `/pa-init` copies them); tooling for this repo only lives in `scripts/`.
- **SSOT rule**: every fact lives in exactly one file. Skill descriptions live ONLY in skill frontmatter (this file does not list them). Inventory is verified by `scripts/validate_dependencies.py` (pre-commit hook), never maintained by hand. PRD = SSOT of a feature; hypothesis file = SSOT of a hypothesis.

## Agents

Models: researcher = sonnet default (`/research` dispatches `model: opus` for market/product types, rare strategic synthesis); evaluator = fable (always the best available model); rest (incl. prd-validator) = sonnet — sonnet is the floor, haiku is not used. Every agent MUST declare `model:` and its `skills:` must exist in `.claude/skills/` (pre-commit verifies).

Effort: always set, never left to a model or account default. Agents declare `effort:` in frontmatter (pre-commit verifies) — evaluator high (verdicts; a miss costs a fix round), researcher, competitor-watcher and prd-validator medium (bounded search and checking). Dispatches with a `model:` override set `effort:` too (`/research` market and product high, `/ship` Explore low, the rest medium); wave sets it per route in `tools/pa/routing.json`.

## Delegation

- Executing a PRD → its own session in its own worktree.
- Independent verification inside a pipeline → a separate fresh session started by the controller script.
- Noisy search or reading inside a live session → a subagent that returns a summary.
- Broad research fan-out → subagents of one type.
- Agent teams are not used (about 7× tokens, no resume).
- The advisor tool is off by default; allowed only for class X PRDs.

## Verification (pizdej protocol)

Source of truth: `verification` skill. Generator–evaluator pattern: ONE `evaluator` agent with fresh context, Evidence Gate (claim without evidence = guess), two lenses (delivery for code, discovery for product work). Verdicts PROCEED/FIX/BLOCKED — no percentage thresholds, no ODI math. Never claim completion without evidence. Evidence comes from a script-built pack (`tools/pa/evidence.py`); a `risk: low` PRD with a green pack and a small diff gets a mechanical verdict without a model (the `verification` skill's Risk rule, applied in `/pizdej` Step 2).

## Output & Cache Discipline (all commands and dispatches)

1. Subagents return data (structured findings/JSON), not documents. The orchestrator writes prose ONCE.
2. Findings-only reports: deviations, not conformance. No tables of OKs.
3. No echo: reference `file:line`, never quote file contents into reports.
4. One saved report per run; chat gets a ≤5-line verdict + path.
5. Cache: stable prompt prefix, variable tail; each subagent warms its own cache entry — same-prefix siblings reuse it only when dispatched after the first entry was written (the Workflow tool staggers its fan-out for this reason; a fork inherits the parent's prefix), so prefer one agent type per fan-out; continue a live agent (SendMessage) instead of respawning; dispatch back-to-back within the cache TTL — 1 hour when `ENABLE_PROMPT_CACHING_1H=1` is set, 5 minutes otherwise (measured 2026-12-07); user gates at pipeline start or end, not mid-flight.

## Worktree Workflow (parallel sessions)

```
Terminal N: claude --worktree task → /ship prd.md (worktree session: no new worktree or branch) → /merge → exit
Main repo:  Safe Cleanup Procedure (copy artifacts, git worktree remove) → git push
```

`/ship` creates its own worktree lazily after GATE 1 (unless already in one). Cleanup at push time, by default with the manual "Safe Cleanup Procedure" of the `using-git-worktrees` skill: copy untracked artifacts (`product/{review,sessions,runbooks,plans,think,UAT,ai_tasks}`) to the main repo, then `git worktree remove` (never `rm -rf` — silently deleted gitignored artifacts caused real data loss). The same steps as a `PreToolUse` hook on `git push` are optional: `scripts/hooks/` (install steps in its README).

## Skills vs Lessons

| System | Purpose | Direction |
|--------|---------|-----------|
| Skills (`.claude/skills/`) | AI's working knowledge | AI reads |
| Lessons (`product/lessons/`) | Human documentation | AI writes, never reads |

Skills must be self-contained (never READ from product/lessons/). To integrate a lesson into AI workflow, extract it into a skill.

## Working with This Repository

- **Adding a skill**: directory + SKILL.md with `name` + specific `description` (what + when, third person — it drives auto-trigger). Big content → lean SKILL.md + `references/` files. Check no name collision with commands (shared namespace).
- **Adding an agent**: only if isolation/fresh-context/parallelism justifies it. YAML frontmatter: `name`, `description`, `model`, `skills`. Prefer general-purpose + skill over a new agent type.
- **Adding a command**: thin launcher with `description`, `allowed-tools`, `argument-hint`; methodology goes in a skill.
- **Pre-commit hook** runs `scripts/validate_dependencies.py` — broken references block the commit.
- **Harness pruning ritual**: every component encodes an assumption about what the model can't do. After each major model/Claude Code release, stress-test assumptions in `docs/harness-assumptions.md` — remove components that are no longer load-bearing. Quarterly: delete skills/agents with no artifacts in product/.

## Plan Files

Every plan file MUST include a **Decisions & Context** section (decisions table, user constraints, exact output paths, out of scope) — it is the only bridge across context boundaries.

## Key Architectural Decisions

- Markdown files: native Claude Code support, git-diffable, zero dependencies.
- Skills consolidated into hubs (2026-06): 68 → 23, content preserved in `references/`.
- Percentage quality gates and ODI scoring removed (2026-06) in favor of generator–evaluator with Evidence Gate.
- Verification history: v3 stack (self-honesty-check + metacognitive-checklist + odi-scoring + quality-gates) → v4 `verification` skill + `evaluator` agent.
- PRD format → execution format (2026-07): executable acceptance criteria (each with a "Verify with") + machine-checkable verification manifest (no self-report) + ask-vs-assume escalation (cap 5, operator/orchestrator, default-if-unanswered) + decomposition gate (one PRD = one run). Product rationale (JTBD/Four Forces/RICE) moved upstream to the hypothesis/`think` spec. Rationale: research `product/research/2026-07-20_ai-agent-task-spec-format.md`. Existing PRDs not migrated; `/ship` native manifest-consumption deferred (degrades gracefully).
- PRD ids are consecutive integers; a shipped PRD is frozen and a fix is a new PRD with `fixes:` (2026-12); checks are a JSON block run by `tools/pa/prd.py verify`.
- Check safety gate frozen at PRD-063 (2026-12-29): a shell denylist never converges; bypass findings go to `docs/check-gate-known-limits.md`, not to PRDs; real isolation, if ever needed, is a sandbox, not more parsing.
- One execution contour (2026-12): the `prd-execution` skill (red checks → tests first → checkpoint commits → mechanical loop → one self-review → closure → ff landing) is followed by wave sessions and `/ship` alike; `/ship` keeps GATE 1, the quality phase and GATE 2 and dropped its explorer, architect, execution-time prd-validator and separate test-writer dispatches (PROVISIONAL in `docs/harness-assumptions.md`).
