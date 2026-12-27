---
description: Create actionable development tasks from user feature requests or bug reports
disable-model-invocation: true
allowed-tools: Task, Read, Edit, Write, Grep, Glob, WebSearch, WebFetch
argument-hint: [describe the feature or bug to create tasks for]
---

# Create PRD

Create actionable, buildable PRDs in Execution Format (`prd-template` skill).

## Effort Level

**Best at `high` effort.** Run `/effort high` if not already set — PRD authoring is intelligence-sensitive; raise effort rather than prompt-engineering around shallow reasoning.

## Arguments

- `$ARGUMENTS` — Feature description or bug report
- **Refined spec**: if the input is a `product/think/*.md` path (`/think`
  output), Read it — its Decisions and Non-goals are settled, do not re-ask
  them in Phase 0; pass the spec to the general-purpose PRD-authoring dispatch as the request basis
- **Hypothesis link**: if the input references a hypothesis (`H-NNN` or a
  `product/hypotheses/H-NNN_*.md` path), Read the H-file first — the PRD must
  implement the minimal slice that tests that hypothesis

## Flags

| Flag | Effect |
|------|--------|
| `--auto` | No-op: there is no confirmation to skip; escalation defaults are still applied without asking |
| `--refine <prd>` | Iterate on an existing PRD (see `--refine` mode) |

---

## Phase 0: Plan

State the plan in at most 3 lines and proceed. Ask only when a required input is missing, and then ask everything in one message.

---

## Phase 1: Delegate to General-Purpose

Dispatch to `general-purpose` agent (`model: sonnet`, `effort: medium`). First instruction inside the prompt below: invoke `Skill(prd-template)` before writing anything else — a subagent only picks up skill content via its own frontmatter or an instruction inside its own dispatch prompt; an orchestrator-side `Skill()` call never reaches the subagent.

```
Create PRD from feature request.

Request: [$ARGUMENTS]
Hypothesis (only if linked): [H-NNN path + falsifiable statement, metric,
success_criteria, kill_criteria — the PRD scope must be the minimal
slice that tests this hypothesis; add the H-file under `## Dependencies / References`]

Author the PRD in Execution Format per `prd-template`'s Authoring Steps section (all steps, including the docs/codebase review first and the bias audit last). Invoke `Skill(cognitive-bias-detector)` at that bias audit, once the draft and its defaults exist — not before.

Output location: product/prd/NNN_{kebab-case}.md — NNN from `python3 tools/pa/prd.py next-id` (id: PRD-NNN matches it)
Format: Use prd-template skill (Execution Format)

Critical rules:
- One PRD = one verifiable outcome, completable in a single run
- All "reuse/touch" claims verified against code (no mirages)
- Occam's Razor (prefer simple solutions)
- Every check in the `## Checks` JSON block has a `cmd` (or `manual`); no subjective adjectives
- Product rationale (JTBD/Four Forces) stays upstream (H-NNN / think spec), not in the PRD body
- Project skills: when `.poweragents/skills.json` exists (written by `/pa-init`), read it and put
  into the frontmatter `skills:` the project skills whose description matches the work — names
  only; none is a valid answer. Without that file skip this step.
```

---

## Phase 1.2: Script Checks

Run on the draft (from the repo root):

```bash
python3 tools/pa/prd.py lint <prd>          # format: frontmatter, filename, checks block
python3 tools/pa/prd.py verify <prd> --red  # every new check fails, every guard passes
```

A non-zero exit is a HIGH issue for the quality gate (Phase 1.6), with the printed lines as its text.

---

## Phase 1.4: Background Quality Analysis

After the script checks, run adversarial review and fact-check in parallel:

**Dispatch both agents in a SINGLE message** (one Agent tool block with 2 invocations) so they execute concurrently. Sequential dispatch is incorrect here.

> **If you dispatch these sequentially instead of in parallel, you have misunderstood this instruction.**

**Agent 1: prd-validator** (fact-check)
```
Agent:
  subagent_type: prd-validator
  model: sonnet
  effort: medium
  prompt: |
    Validate this PRD against the actual codebase.
    Check: do referenced files exist? Do referenced functions/classes exist?
    Are pattern assertions accurate? Do referenced dependencies exist?
    PRD: [general-purpose PRD-authoring output]
    Return: PASS/CONCERNS/FAIL with specific issues.
```

**Agent 2: evaluator** (adversarial review, discovery lens)
```
Agent:
  subagent_type: evaluator
  prompt: |
    mode: prd-review
    Review this draft PRD against Execution Format. For each section, check:
    - Checks block: each criterion has a runnable `cmd` (or an exact `manual` step); none subjective (disagreement test)
    - Tests first names what is written and run red before implementation
    - Escalation: material ambiguities raised (not silently guessed); each blocker has Ask + default
    - Decomposition: within the upper and lower bounds of the prd-template Decomposition Gate
    - Context for Execution self-contained; unstated assumptions; unaddressed edge/unhappy paths
    PRD: [general-purpose PRD-authoring output]
    Return: structured list of {section, issue, severity: HIGH/MED/LOW, suggested_fix}
```

Wait for both to complete. Combine results into quality assessment.

---

## Phase 1.6: Adaptive Quality Gate

Combine results from Phase 1.4 to determine quality level:

| Evaluator result | Fact-Check | Quality | Action |
|-----------|-----------|---------|--------|
| No HIGH issues | PASS | **HIGH** | Auto-save PRD, show summary |
| No HIGH issues | CONCERNS | **HIGH** | Fix minor concerns, auto-save |
| HIGH issues found | PASS | **LOW** | Auto-fix once, then re-assess |
| HIGH issues found | FAIL | **LOW** | Show all issues, ask user |
| Any | FAIL (critical) | **LOW** | Show issues, ask user |

### Escalation Resolution (before save)

If the draft's `## Open Questions / Escalation` table has blocking rows, resolve them BEFORE saving:
- Batch them (max 5) into a SINGLE `AskUserQuestion` to the operator; apply each answer.
- For any left unanswered — or under `--auto` — apply the row's stated **Default if unanswered** and
  move it into Assumptions. Never leave an unresolved blocker in a saved PRD.
- Rows addressed to `orchestrator` (not `operator`) are answered from context here, not asked.

Then set `status: ready` and proceed. Skip entirely if the table is empty (the common case — keeps
the happy path human-free unless a material ambiguity genuinely exists).

### Quality HIGH path (happy path — no human involvement)

1. Auto-save PRD to `product/prd/NNN_{kebab-case}.md` (NNN from `prd.py next-id`)
2. Show summary:

```
## PRD Created

**Saved:** product/prd/XXX.md
**Fact-check:** PASS
**Adversarial review:** [N] notes (no critical issues)

### Notes (for future refinement):
- [MED] [section]: [issue] — [suggested fix]
- [LOW] [section]: [issue] — [suggested fix]

Use `/create-prd --refine product/prd/XXX.md` to address these notes.
[If hypothesis-linked] Next: /hypothesis ship H-NNN product/prd/XXX.md (status → building), then /ship.
```

### Quality LOW path (requires user input)

1. Show all CRITICAL/HIGH issues:

```
## PRD Quality Check: Issues Found

**Fact-check:** [PASS/CONCERNS/FAIL]
**Adversarial review:** [N] critical issues

### Issues requiring attention:
- [HIGH] [section]: [issue] — [suggested fix]
- [HIGH] [section]: [issue] — [suggested fix]

**What next?**
- `refine: <feedback>` — re-generate with your guidance
- **stop** — discard draft
```

2. If user types `refine:`: re-dispatch `general-purpose` (same `Skill(prd-template)` first-instruction and bias-audit step) with (original request + current draft + feedback), then re-run Phase 1.4
3. Hard cap: 5 refinement iterations. After 5th, force `approve / stop`.
4. If user types `stop`: discard and exit.

### Auto-fix for HIGH issues (max 1 cycle)

If DA found HIGH issues but fact-check passed:
1. Re-dispatch `general-purpose` (same skills-first instruction) to fix ONLY the HIGH issues (one cycle)
2. Re-run prd-validator on fixed draft
3. If fixed draft passes → quality HIGH, auto-save
4. If fixed draft still has issues → quality LOW, show to user

**IMPORTANT:** Auto-fix runs AT MOST ONCE. If the fix introduces new issues, they become MED warnings, not another auto-fix trigger.

### --refine mode

Support: `/create-prd --refine product/prd/existing.md`

1. Read the existing PRD file
2. Show compact preview
3. Ask user: `refine: <feedback>` or `stop`
4. On refine: re-dispatch `general-purpose` (same skills-first instruction) with (existing PRD content + feedback)
5. Re-run Phase 1.4 (quality analysis)
6. Re-assess quality (same HIGH/LOW logic)

---

## Output

- **Location**: `product/prd/`
- **Naming**: `NNN_{kebab-case-description}.md`, NNN from `python3 tools/pa/prd.py next-id`
- **Format**: Execution Format (prd-template skill)
- **Refinement**: Use `/create-prd --refine product/prd/<file>.md` to iterate on an existing PRD

---

## Usage Examples

```bash
# Create feature task
/create-prd Add Google OAuth login

# Create bug fix task
/create-prd Fix mobile login redirect

# Apply escalation defaults without asking
/create-prd --auto Implement dark mode toggle

# Refine an existing PRD
/create-prd --refine product/prd/001_user-authentication.md

# PRD that tests a hypothesis (links H-file, suggests /hypothesis ship)
/create-prd product/hypotheses/H-001_busy-parents.md
```
