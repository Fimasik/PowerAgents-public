---
description: Research with mandatory discovery phase for market, technical, or product research
disable-model-invocation: true
allowed-tools: Agent, Task, Read, Write, Bash, Glob, Grep, Skill, WebSearch, TaskCreate, TaskUpdate, TaskList, TaskGet
argument-hint: [research topic or question] [--auto] [--type=market|tech|product] [--verbose]
---

# Research Workflow

Structured research: discovery → parallel multi-dimension research → synthesis
→ evaluator check → one saved report. Methodology: `research-methodology` skill.

## Pipeline

| Phase | Who | Output |
|-------|-----|--------|
| 0–1. Plan & Discovery | Orchestrator | Plan + 3–5 questions in one message; each answered or defaulted |
| 2. Parallel research | `researcher` × N dimensions | Structured findings per dimension |
| 3. Synthesis + counter-evidence | Orchestrator | Draft report |
| 3.5. Viability verdict (add-on products) | Orchestrator | BUILD / DON'T BUILD / CONDITIONAL + native-parity table |
| 4. Evaluator check | `evaluator` (discovery lens) | PROCEED / FIX / BLOCKED verdict |
| 5. Save | Orchestrator | `product/research/YYYY-MM-DD_[topic-slug].md` |

## Phase 0–1: Plan & Discovery

Parse `$ARGUMENTS`, detect type (market/tech/product or `--type`). In one
message, present a 4-line plan together with 3–5 discovery questions
(constraints, decision at stake, prior knowledge), each with the default that
will be used if it is not answered. If constraints are unclear, push back in
that same message. Then proceed on the answers — there is no separate plan
approval. `--auto` = take every default, without waiting.

## Phase 2: Parallel Research

Select the `researcher` agent (`.claude/agents/research/researcher.md`) — one
agent serves all three research types — and dispatch it across dimensions
**in a single message** (web research / codebase analysis / documentation, as
applicable). Same agent type for all dimensions — one agent type per fan-out, per
the cache discipline in CLAUDE.md.

Model tiering is set at dispatch time, not in the agent's frontmatter
(frontmatter default: `sonnet`):

| Research type | Dispatch `model:` / `effort:` | Dispatch prompt |
|---------------|-------------------|-----------------|
| `--type=market` | `model: opus`, `effort: high` | research prompt as-is |
| `--type=product` | `model: opus`, `effort: high` | prepend, as the FIRST line of the prompt text: Glob `**/skills/ajtbd-methodology/SKILL.md` (project `.claude/` first, then `~/.claude/`, then wherever the plugin installed it), Read it before beginning research; none found → say so, do not guess. |
| `--type=tech` | none — agent default (`sonnet`, `effort: medium`) | research prompt as-is |

The product-type line goes INSIDE the dispatch prompt text: a subagent only
receives knowledge via its `skills:` frontmatter or an instruction written in
its prompt — an orchestrator-side `Skill()` call never reaches it.

Each dispatch returns **structured findings, not a report**:

```
{"findings": [{"claim": "...", "sources": ["url (date)"], "confidence": "high|medium|low"}],
 "gaps": ["..."], "counter_evidence": ["..."]}
```

## Phase 3: Synthesis

Orchestrator merges (conflict rules from `research-methodology`): convergent →
HIGH confidence; divergent → convergence > source primacy > recency >
specificity; gaps → Limitations section. Actively search counter-evidence for
the top-3 conclusions before writing.

## Phase 3.5: Viability Verdict (add-on products only)

Applies when the researched product sits on a platform the user does not control —
browser extension, plugin, wrapper, integration, "X for Y", bot, theme, userscript.
Skip for everything else.

1. **Native-parity table** — one row per requirement, taken verbatim from the user's
   request and its acceptance criteria. Do NOT re-decompose them: the all/most threshold
   below is gameable by splitting and merging rows. Each row: does the host platform
   already provide this out of the box, with nothing installed? Fill from live probes
   (Rule 1), not documentation.
2. **Verdict** — an explicit `BUILD` / `DON'T BUILD` / `CONDITIONAL ON <what>` section in
   the report. Every row already provided → DON'T BUILD. Most rows → CONDITIONAL, and name
   the row the product exists for.
3. **No-effect check** — run the recommended architecture against "everything native
   works". Does a path remain producing a result *different from* native? Two failures:
   *no-op* (a "the platform will cope, don't intervene" branch that always fires) and
   *duplication* (always acts, arrives where the platform already was — only the row count
   reveals this one).

## Phase 4: Evaluator Check (replaces percentage gates and self-audit)

ONE `evaluator` dispatch, discovery lens: completeness vs the discovery
questions, counter-evidence actually considered, assumptions surfaced, source
quality, Claim Grounding rules below. FIX → address findings and re-dispatch;
round count comes from
**When to Stop Re-Verifying** in the `verification` skill, not a fixed number.
BLOCKED → report what is missing and stop.

## Phase 5: Output (write once)

The saved report IS the deliverable. In chat: TLDR + key findings + path —
do not restate the report. Findings-only; sources cited with dates; no echo of
long quotes.

## Flags

| Flag | Effect |
|------|--------|
| `--auto` | Take every discovery default; do not wait for answers |
| `--type=X` | Force researcher type (market/tech/product) |
| `--verbose` | Show detailed methodology |

## Mode Gate

**MODE: RESEARCH** — no code is written. Report is the final output; the user
explicitly starts implementation separately.

**PRDs are implementation.** A PRD commits to what gets built and is the artifact the user
approves or rejects after seeing the findings; authoring one in the same turn as the report
skips that decision. This holds even when the request named PRDs up front — the findings may
change whether they should exist. Deliver the report, then author PRDs in a following turn.
Additionally, a load-bearing claim still capped at MEDIUM under Claim Grounding Rule 1 blocks
PRD authoring outright, and where Phase 3.5 applies its verdict must be BUILD (or the user,
having seen a different verdict, chooses to proceed anyway).

## Routing Exclusion: Binary Fact-Checks

`/research` is NOT for binary fact-checks (Claude Code features/flags,
PowerAgents' own commands/skills/agents, the runtime environment, "does X
exist"). These are introspective questions — lighter path:

1. **Direct inspection** — read the actual file that defines the feature.
2. **Ask the user to verify** — runtime claims need the user to run the command
   (primary-source test; see `research-methodology` Claim Grounding Rule 1).
3. **At most one targeted web fetch** — official docs only.
4. **Never** dispatch research subagents for these — multi-source synthesis
   turns source-silence into "feature doesn't exist".

Detection heuristic: answerable with yes/no or a single CLI invocation → not a
research task; say so explicitly and inspect directly.

## Claim Grounding

Every report MUST apply the Claim Grounding Rules (`research-methodology`):

- **Rule 1** — Verify-Then-Ask for runtime claims: probe it yourself when the system is
  reachable and the probe is in the right environment, above the layer under test, and
  discriminating; otherwise cap MEDIUM and ask the user
- **Rule 2** — Source-silence ≠ source-denial (cap LOW for non-existence claims)
- **Rule 3** — Absolute quantifier gate ("only", "never", "cannot" need independent verification)
- **Rule 4** — Scope-of-evidence check (narrow finding ≠ broad conclusion)
- **Rule 5** — Introspective routing (see Routing Exclusion)

Every report includes **Limitations & Unverified Claims**: source-silence
claims, unverified Rule-1 claims, unconfirmed absolute quantifiers.
