---
name: project-estimation
description: Use when estimating a project, sizing a team or preparing a bid from an SOW, RFP or brief ("оцени проект", "сколько это займёт и стоит", "estimate this RFP"). Scope decomposition, FTE and hours, Lean and Conservative scenarios, anti-underbid calibration.
---

# Project Estimation (competitive outsourcing bids)

Turn an SOW / RFP / brief into a **defensible, minimal-but-realistic** effort estimate that wins the bid without losing margin. Built for outsourcing vendors in high-competition markets: the goal is the **lowest number you can defend**, not the lowest number you can write.

## When to Use

- Converting an SOW / RFP / project brief into FTE / Months / Hours.
- Sizing a delivery team or preparing a commercial proposal.
- Any "how much / how many people / how long" question on a software build or rebuild.
- The user mentions: estimate, bid, proposal, RFP, tender, effort, staffing, team size.

## Core Principle

> **Lean ≠ underbid.** You go lean by *doing less work* (reuse + managed services + dropping out-of-scope roles), not by *pricing the same work cheaper*. Every cut must be a defensible delivery decision you can show the client.

---

## The Pipeline (7 steps)

| # | Step | Output |
|---|------|--------|
| 1 | Scope decomposition | What's IN / OUT; droppable roles; greenfield vs rebuild |
| 2 | Discovery questions | Constraints that change the numbers (ask before estimating) |
| 3 | Calibration research *(recommended)* | Build-vs-buy options + effort benchmarks |
| 4 | Work-package decomposition | Bottom-up eng-PM per requirement, mapped to SOW refs |
| 5 | Role & team shaping | Roles, FTE, Months — reconciled to eng-PM |
| 6 | Two scenarios | Lean (bid) + Conservative (margin floor) |
| 7 | Commercial structuring | Discovery-fixed + re-baseline; options separable |

---

## Step 1 — Scope decomposition

Read the source document fully **before** estimating. Extract:

| Extract | Why it matters |
|---------|----------------|
| **In-scope capabilities** | The work you estimate |
| **Explicitly OUT of scope** | Drops whole roles — the cheapest win |
| **Greenfield vs rebuild/migration** | Rebuild = ~15-25% discount on *discovery/design only* |
| **Non-functional requirements** | GDPR/security/SLAs/compliance inflate QA + cross-cutting effort |
| **Deliverables list** | Docs, migration, eval suites, packaging are real eng-PM, not free |
| **Acceptance criteria** | Defines the QA load and the "done" bar |
| **Annexes / reference material** | If unseen → ±20% uncertainty → drive change-control |

**Droppable-role scan (biggest competitive lever):**

| If the SOW says… | Then… |
|------------------|-------|
| "frontend out of scope" | **FE role = 0** |
| "infrastructure / deployment is the client's" | **DevOps → 0.3-0.5 FTE** (packaging + CI only, not infra) |
| "integrate the client's existing X" | **Reuse, don't rebuild X** (X = auth, gateway, proxy, pipeline) |
| "design-only / forward-compatible, not build" | Estimate **data-model design**, not implementation |
| "optional / priced separately" | Pull into a **separable line item**, not the base |

---

## Step 2 — Discovery questions (ask before you estimate)

These materially change the numbers. Ask them; don't assume.

| # | Question | Why it swings the estimate |
|---|----------|----------------------------|
| 1 | **Timeline**: derive minimal-realistic, hit a fixed deadline, or conservative? Produce **1 or 2 scenarios**? | Drives Months and whether you output Lean only or Lean+Conservative |
| 2 | **Cost basis**: hours only / hours + money / rate-card? What hours-per-month constant? | Output format; whether you compute € |
| 3 | **Delivery model**: nearshore / offshore / region-agnostic? | Rate & trust narrative (affects price, less so hours) |
| 4 | **Scope boundaries**: confirm IN/OUT (esp. frontend, infra, integrations) | Drops roles |
| 5 | **Optional scope**: include in base / exclude / quote separately? | Base total |
| 6 | **Quality bar**: SLAs, accuracy targets, compliance, security? | QA ratio + cross-cutting load |

> Default hours-per-month constant: **160 h** (~20 working days). State it and make it rescalable (152 → ×0.95, 168 → ×1.05, 176 → ×1.10).

---

## Step 3 — Calibration research (recommended)

Dispatch **two parallel research streams** before finalizing numbers (keeps you honest and arms the "why we're cheaper" story):

1. **Build-vs-buy / reuse** — for each major capability, find managed services or OSS that *remove* engineering hours while respecting hard constraints (data residency, licensing, security). Output: capability → recommended approach → effort impact → risk.
2. **Effort & team benchmarks** — comparable-project person-months, team-composition ratios, and the line items most commonly under-estimated. Output: ranges + a calibration verdict on your bottom-up number.

If you can't research, the calibration constants below are the fallback.

---

## Step 4 — Work-package decomposition (bottom-up)

Decompose scope into work packages. For each, estimate **engineering person-months (eng-PM = backend + ML/data combined)**, and **map it to a source reference** (proves coverage, makes the number defensible).

```
| # | Work package | SOW ref | Lean eng-PM | Cons eng-PM |
```

- Estimate **with build-vs-buy levers already applied** for the Lean column (that's what makes Lean real).
- Include deliverables as work packages: migration, eval/test suites, docs, packaging, cutover, **Discovery itself**.
- Sum the columns → base eng-PM (Lean) and base eng-PM (Conservative).

**The most under-estimated packages — never lowball these** (research-backed):

| Package | Trap |
|---------|------|
| Integration / glue / self-healing | 40-60% of production effort hides here |
| Data migration + validation | "2 weeks → 6 weeks" (~×3) on parallel-run validation |
| Accuracy / quality stabilization (e.g. ≥90%) | Fast to demo, slow to stabilize the long tail |
| Multi-provider / multi-target abstraction | Code is cheap; the **test matrix doubles** |
| Security / compliance hardening | Recurring, never "done" |

---

## Step 5 — Role & team shaping

Convert eng-PM into a team. Reconcile: **Σ(engineering FTE × Months) must ≈ total eng-PM.** (Common error: a team table that can't actually deliver the work-package hours.)

### Role-selection heuristics

| Role | Include when | Reduce / drop when | Typical FTE (lean) |
|------|--------------|--------------------|--------------------|
| **Tech Lead / Architect** | Always (owns architecture, decision log, delivery-lead). Codes ~60-70%. | Never drop — dropping it is the classic underbid | 1.0 |
| **Backend / core engineers** | The project itself | — | 2-4 |
| **ML / LLM / Data engineer** | Applied LLM/ML, eval suites, accuracy tuning | Pure CRUD app | 1.0 (rarely a "science pod") |
| **QA** | Always; heavier for mission-critical | Light internal tooling | 0.6-1.0 |
| **BA** | Discovery, client-facing requirements, decision log | Tech Lead can absorb | 0.3-0.5 |
| **DevOps** | Packaging, CI, observability wiring | **Infra out of scope → 0.3-0.5** | 0.3-0.5 |
| **PM** | Large/multi-stream programs | Small team → split across Tech Lead + BA | 0 (folded) |
| **Frontend** | UI in scope | **UI out of scope → 0** | 0 |

### Applied-AI note
For LLM/RAG products you *orchestrate* foundation models (not train them): **1 ML/LLM-leaning engineer** + LLM-capable backend engineers. A separate data-science function is rarely justified.

### The H formula
```
H (total person-hours for a role) = FTE × Months × 160
```
- FTE = load (3.0 = three full-time; 0.5 = one at half-time).
- Months = engagement duration of that role (incl. its share of Discovery → build → cutover → stabilization).

---

## Step 6 — Two scenarios

| Scenario | What it is | How to build it | Use |
|----------|-----------|-----------------|-----|
| **Lean (minimal-realistic)** | Lowest *defensible* number | Bottom-up eng-PM **with all build-vs-buy levers** + lean overhead | **Headline bid** |
| **Conservative (lower-risk)** | Margin floor | Lean **+ 25-35% buffer** concentrated on the under-estimated packages + heavier QA (1:2) + longer calendar | **Internal floor** — do not show the client |

**Rule:** bid Lean, hold Conservative internal. The delta between them is your risk exposure. Going below the Lean base = entering the underbid zone consciously.

---

## Step 7 — Commercial structuring (protect margin while bidding low)

| Lever | How | Effect |
|-------|-----|--------|
| **Discovery as a fixed gate** | Quote Discovery (~2-3 wks) fixed; the build is **indicative → firm quote at Discovery exit** (via change-control) | Small client commitment + you firm the price with full information |
| **Re-baseline clause** | State Phase-1 figures are good-faith estimates, firmed within ±10-15% at Discovery | Protects you if annexes reveal more complexity |
| **Options separable** | Quote optional scope as add-on lines even if "included" | Client can drop them; headline stays low |
| **Change-control on unseen material** | Tie estimate to annex availability & corpus quality | Material deviation → re-baseline, not eaten margin |

> Phase 0 (Discovery) is **part of** the total, not additive. Say so explicitly so the client doesn't sum them.

---

## Calibration constants (anti-underbid)

| Constant | Value | Source-type |
|----------|-------|-------------|
| **Overhead on top of eng-PM** | QA 20-30% • BA/PM 10-20% • DevOps 8-20% (lighter if infra out) | benchmark |
| **QA : Dev ratio** | 1:3-1:4 normal; **1:2 for mission-critical** (insurance, fintech, GDPR, high SLA) | benchmark |
| **Integration share of effort** | 40-60% of production build | benchmark |
| **Migration blowout** | ~×3 on validation if naively scoped | benchmark |
| **Rebuild discount** | ~15-25%, **discovery/design only**; **0%** on migration, accuracy, integration, security | directional |
| **Contingency buffer** | 15-25% on the engineering line | practice |

> **The #1 estimation trap:** bidding the engineering-only number as the project total. **All-in ≈ eng-PM + QA + BA + DevOps + coordination.** Always state engineering FTE explicitly and add overhead as named lines.

---

## Output format

1. **TL;DR** — both scenario totals (PM + hours), one line each.
2. **Scope read** — IN/OUT, dropped roles, greenfield-vs-rebuild, top risk drivers.
3. **Role tables** — `Role | FTE | Months | H` per scenario; base + separable optional rows.
4. **Cost-optimization levers** — the build-vs-buy / reuse story with effort impact (this is the competitive narrative).
5. **Risks & assumptions** — unseen annexes, migration volume, accuracy/quality bar, discount-proof items, change-control triggers.
6. **Appendix** — the work-package decomposition table (proves full scope coverage).

---

## Common estimation mistakes

| Mistake | Why it's wrong | Fix |
|---------|---------------|-----|
| Bidding eng-PM as the total | Omits QA/BA/DevOps/lead → instant margin loss | Add overhead as named lines |
| Team table that can't deliver the hours | FTE×Months < Σ work-package eng-PM | Reconcile capacity to eng-PM |
| Discounting the hard parts of a rewrite | Migration/accuracy/security get no rebuild discount | Discount discovery/design only |
| Showing client the Conservative number | Kills your own Lean bid | Keep Conservative internal; protect via re-baseline |
| Forgetting stabilization/warranty cost | Vendor eats it | Budget the post-cutover tail |
| Silent assumptions on unseen material | Scope creep with no recourse | Tie to change-control + Discovery gate |
| Keeping out-of-scope roles | Pays for work that isn't yours | Run the droppable-role scan (Step 1) |

---

## Quick Reference Card

```
H = FTE × Months × 160                 (rescale 152/168/176 as needed)

Lean  = bottom-up eng-PM (with reuse/buy levers) + lean overhead   → BID
Cons  = Lean + 25-35% buffer on risky items + heavier QA           → FLOOR (internal)
All-in = eng-PM + QA + BA + DevOps + coordination   (never bid eng-only)

Droppable roles:  no frontend → FE=0 | infra out → DevOps 0.3-0.5
Discount:         rebuild = -15-25% on discovery/design ONLY
Under-est. traps: integration(40-60%) · migration(×3) · accuracy · test-matrix · security
Commercial:       Discovery fixed → build re-baselined ±10-15% ; options separable
```
