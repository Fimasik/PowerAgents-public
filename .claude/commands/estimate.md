---
description: Estimate a competitive outsourcing bid from an SOW/RFP/brief — scope decomposition, FTE/Months/Hours, Lean/Conservative scenarios, build-vs-buy levers, client-facing proposal
disable-model-invocation: true
allowed-tools: Read, Write, Bash, Agent, Task, AskUserQuestion, Skill, TaskCreate, TaskUpdate, TaskList, TaskGet
argument-hint: [path to SOW/RFP/brief] [--auto] [--lean-only] [--no-research] [--include-optional] [--pdf]
---

# /estimate — Competitive Bid Estimation

Turn an SOW / RFP / brief into a **minimal-but-defensible** effort estimate that wins the bid without losing margin. Thin orchestrator over the **`project-estimation`** skill.

## Effort Level

**Best at `high` effort.** Run `/effort high` if not already set. Estimation is intelligence-sensitive — do not prompt-engineer around shallow reasoning, raise effort instead.

## Driven by skill

**Before anything else, invoke the `project-estimation` skill** (Skill tool) to load the methodology (7-step pipeline, role heuristics, H formula, anti-underbid calibration constants, output format). This command is the orchestration shell; the skill is the brain.

## Pipeline

| Phase | Owner | Gate | Output |
|-------|-------|------|--------|
| 0. Plan | Orchestrator | — | Estimation plan |
| 1. Scope intake & decomposition | Orchestrator | Source read fully | IN/OUT, droppable roles, greenfield-vs-rebuild |
| 2. Discovery | Orchestrator | Answers provided | Constraints (timeline, cost basis, scope, options, quality bar) |
| 3. Parallel calibration research | 2 × `researcher` | Findings returned | Build-vs-buy options + effort benchmarks |
| 4. Estimate synthesis | Orchestrator | **Calibration Gate** | Two scenarios + WBS |
| 5. Output | Orchestrator | Files written | Internal map + client proposal (+ PDF) |

## Phase 0 — Plan

Resolve the source path from `$0` (first argument). State the plan in at most 3 lines and proceed. Ask only when a required input is missing, and then ask everything in one message.

## Phase 1 — Scope intake & decomposition

1. **Read the source document fully** (Read tool) before estimating. If the path is missing/unreadable, stop and ask.
2. Apply skill Step 1: extract IN-scope, **explicitly OUT-of-scope**, greenfield-vs-rebuild, non-functional requirements, deliverables, acceptance criteria, annex availability.
3. Run the **droppable-role scan** (no frontend → FE=0; infra out → DevOps 0.3–0.5; "integrate existing X" → reuse not rebuild; "design-only" → design effort only; "optional/separate" → separable line).
4. Note unseen annexes/reference material as ±20% uncertainty → drives change-control.

## Phase 2 — Discovery

Ask the skill's 6 discovery questions via **AskUserQuestion** (group into one call where possible): timeline approach (1 or 2 scenarios), cost basis + hours/month constant, delivery model, scope boundaries, optional-scope handling, quality bar.

Gate: if constraints materially unclear, push back before estimating.

Under `--auto`, use defaults: **two scenarios** (Lean + Conservative), **hours-only @ 160 h/PM**, **region-agnostic**, **optional scope separate** (or folded if `--include-optional`), quality bar inferred from the SOW.

## Phase 3 — Parallel calibration research

Unless `--no-research`, **dispatch 2 `researcher` agents (`model: sonnet`, `effort: medium`) in a SINGLE message** (two Agent invocations) so they run concurrently:

```
Subagent 1 (researcher, model: sonnet, effort: medium): Build-vs-buy / reuse
  - For each major capability: managed-service or OSS that REMOVES eng hours
    while respecting hard constraints (data residency, licensing, security).
  - Return: capability → approach → build/buy/reuse → effort impact → risk.

Subagent 2 (researcher, model: sonnet, effort: medium): Effort & team benchmarks
  - Comparable-project person-months, team-composition ratios, and the line
    items most commonly under-estimated. Challenge the bottom-up number.
  - Return: ranges + a calibration verdict.
```

> Both calls MUST be in the same message turn. If `--no-research`, skip and rely on the skill's built-in calibration constants.

## Phase 4 — Estimate synthesis

Apply skill Steps 4–6:
- **Work-package decomposition** (bottom-up eng-PM, each mapped to a source reference — proves coverage). Apply build-vs-buy levers to the Lean column.
- **Role & team shaping** — reconcile `Σ(eng FTE × Months) ≈ total eng-PM`. Use the role heuristics; `H = FTE × Months × 160`.
- **Two scenarios** — Lean (bid) and Conservative (internal floor). Under `--lean-only`, produce Lean only.

### Calibration Gate (anti-underbid) — BLOCKING

Before writing output, verify against the skill's calibration constants:

| Check | Pass condition |
|-------|----------------|
| All-in ≠ eng-only | QA + BA + DevOps + coordination added as named lines |
| Capacity reconciled | `Σ(eng FTE × Months) ≈ Σ work-package eng-PM` |
| Discount-proof items | migration / accuracy / integration / security NOT given rebuild discount |
| Overhead sane | QA:dev ≥ 1:3 (≥1:2 for mission-critical), DevOps lighter only if infra out of scope |

If any check fails, revise before output. (Optionally cross-check with the `verification` skill, discovery lens.)

## Phase 5 — Output

Derive output paths from the source file stem (e.g. source `foo_SOW.md` → outputs in the **same directory**):

| File | Content | Language |
|------|---------|----------|
| `<stem>_estimate.md` | Internal: both scenarios, role tables, levers, risks, WBS appendix | User's language |
| `<stem>_proposal_EN.md` | Client-facing: **Lean only**, Discovery-fixed + re-baseline, single final table | English |

Use the skill's **Output format** section for structure. **Never expose the Conservative number to the client** — it lives in the internal file only; the re-baseline clause protects margin instead.

### PDF (if `--pdf`)

Generate a PDF of the client proposal. Prefer the `/md-to-pdf` skill; if `xelatex` is unavailable, fall back to **pandoc → styled HTML → Chrome headless (A4, `--no-pdf-header-footer`)**. Always use **quoted absolute paths** (output dirs may contain spaces). **Security:** never pass `$ARGUMENTS` directly to a shell — use the resolved, validated file path only.

## Flags

| Flag | Effect |
|------|--------|
| `--auto` | No plan confirmation to skip; still skips the discovery questions and uses defaults |
| `--lean-only` | Produce only the Lean scenario |
| `--no-research` | Skip parallel calibration research; use skill constants |
| `--include-optional` | Fold optional scope into the base map (default: separable line) |
| `--pdf` | Also render the client proposal to PDF |

## Mode Gate

**MODE: ESTIMATION** — no implementation code is written. The estimate documents are the final output. The user must explicitly start a separate command to build anything.
