---
description: Evidence-based completion check (pizdej protocol). Two lenses - delivery for code, discovery for product work. Finds problems BEFORE they reach production.
disable-model-invocation: true
allowed-tools: Agent, Task, SendMessage, Read, Write, Glob, Grep, Bash
argument-hint: [what to check - "this" for current context, file path, or description]
---

# Pizdej Check

> "Better to find all problems once than not know what I don't know"

Methodology lives in the `verification` skill (two lenses, Evidence Gate,
output contract). This command is the thin launcher.

## Workflow

### Step 1: Parse subject

`$ARGUMENTS`: `"this"` → current work in conversation; file path → that
deliverable; description → locate the relevant outputs.

### Step 2: Evidence pack and the risk rule

**TRIVIAL** per the `verification` skill scaling (1 file, <20 lines, docs/config):
the inline 3-point self-check, verdict in chat, STOP — no pack, no agent, no report.
A discovery-lens subject (research, PRD text, hypothesis — no code diff): no pack,
go to Step 3 with `Evidence pack: none`.

Otherwise build the evidence pack — one script run; the checks run here once, not
again in the evaluator:

```bash
python3 tools/pa/evidence.py pack [--prd <PRD path>] [--base <ref>]   # prints the pack path
```

`--prd` when the subject is a PRD; `--base` when the work is not a branch off the
landing target (already landed, or committed on it). No `tools/pa/evidence.py` in
this repository → no pack; continue without it. Exit 2 (no landing target found) →
re-run with `--base`.

Apply the `verification` skill's Risk rule to the pack: when it holds, the verdict is
PROCEED (mechanical) with no agent and no saved report, and you STOP; otherwise continue.

### Step 3: Dispatch ONE evaluator

Single `evaluator` agent (fresh context). Keep the prompt prefix
stable; the variable parts (subject, pack, budget) go in the tail — cache discipline.
Call budget by the PRD's `class`: S 10, M 20, L 30, X 45; no class → 20.

```
Agent:
  subagent_type: evaluator
  prompt: |
    Verify this work against its spec. Follow your verification methodology
    and return raw JSON per the Evaluator Output Contract.

    Pass POINTERS to artifacts (paths + line ranges), not your classification
    of them. Any label the evaluator needs for scope enters as a claim to
    verify ("logged as X — confirm against the file"), never as a background fact.

    Lens: [delivery | discovery | both]
    Spec: [path(s) + line range to the PRD / acceptance criteria / task file —
           not a paraphrase of what it requires]
    Subject: [path(s) to what is claimed complete; any completeness or "what
              changed" label as "logged as X — confirm against the file"]
    Evidence pack: [path printed in Step 2, or "none"]
    Call budget: [N] tool calls
```

Do NOT dispatch a second challenger agent and do NOT verify inline — one
fresh-context evaluator is the design. Keep its agent id: Step 5 continues it.
A round the budget cut short returns its unreached checks as `budget` findings,
so it is FIX, never PROCEED.

### Step 4: Report (write once)

1. Render the evaluator JSON into `product/review/YYYY-MM-DD_[slug]-pizdej.md`
   — findings-only, `file:line` references, no echoed code. Carry `nits` across
   as one short list; they are cheap to keep and unfalsifiable once dropped.
   State **which row of "When to Stop Re-Verifying" ended the loop** and whether
   the final state was reviewed or only checked mechanically — "nothing left to
   find" and "only my own patch's findings left" hand over differently.
2. In chat: verdict (**PROCEED / FIX / BLOCKED**), top findings (≤5 lines),
   report path. Nothing else — the file IS the report.

### Step 5: If FIX

Apply the listed fixes, rebuild the pack (Step 2 command), then **continue the
same evaluator** with `SendMessage` (to: its agent id from Step 3): the message
names the findings being answered, what the fix changed (commit range or hunks)
and the new pack path, and scopes the round to those findings and the new diff.
Its context already holds the spec and the first reading, so the round does not
re-read them. A new dispatch (same prompt, updated tail) only when the
first evaluator is gone — `SendMessage` fails or the session was restarted.
A `budget` finding needs no fix: continue the same evaluator with a fresh call
budget naming the unreached checks; nothing else changes in that round.
How many rounds this takes is read off the findings, not chosen — see
**When to Stop Re-Verifying** in the `verification` skill. Escalate to the user
early only when a finding has no known fix or the fixes are outside your scope;
a loop that is still returning pre-existing findings has not stalled, it is
working.

The fix is new unverified content, not a correction that inherits the review's
authority. Before continuing the evaluator: re-read it as a first draft, run the
document's own invariants over the new text specifically, and check every place
the changed fact appears rather than only where the finding pointed. Name what
the fix changed in the continuation message so the evaluator checks the patch, not
just the finding — this is also what lets the evaluator set `origin` on each
finding, which is what makes the stopping rule factual instead of intuitive.

Mechanical checks passing is not evidence a fix is sound. Counts, greps and
build exit codes stay green through the defects fixes actually produce: a
paragraph contradicting another, a term the fix invented and never defined, a
rule that exempts one case of six, a claim the fix's own citation disproves.
Sweep the interaction surface by hand — the sections the new text cites, and
the sections stating the rule it changed — and grep every term the fix
introduces, since exactly one hit means it was never defined.

## When to Use

- Before ANY claim of completion (code or product work)
- After research/PRD/estimate to check nothing was missed
- Before launching a hypothesis (discovery lens: falsifiability)

## When NOT to Use

- Typo-level fixes (common sense)
- Mid-implementation (verify outcomes, not work-in-progress)
