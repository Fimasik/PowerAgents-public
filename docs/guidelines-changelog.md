# Guidelines Changelog

The history of changes and removed components. It keeps this name because `.claude/commands/learn.md`, `README.md` and old entries link to it.
The guidelines themselves live in the skills and `CLAUDE.md`.

This file tracks improvements to agent guidelines over time. Use it to document:
- Recurring errors and their prevention rules
- Successful patterns worth preserving
- Agent prompt enhancements

## How to Use This File

After each significant session:

1. **Note any recurring issues** - If an agent made the same mistake multiple times, document it here
2. **Record successful patterns** - What worked well? Document it for future reference
3. **Track agent updates** - When you modify an agent, note what changed and why

---

## Changelog

### 2026-08-24 - Research must answer "should this be built", not only "how"

**Trigger**: a `/research` run on a Chrome-extension idea. The report established that the
requested feature set matched YouTube's built-in shortcut — 7 rows of 7 — but nothing in the
pipeline was responsible for saying so as a verdict, and four PRDs were authored in the same turn.
The user's own check then refuted the premise and the product was dropped. 470 lines of PRD
discarded; no code written.

**The interesting part is not the miss, it is why the review loop did not catch it.** Three
evaluator rounds ran. They checked the report against its spec, and a viability verdict was not in
that spec, so its absence could not be a finding. Worse, the loop actively *demoted* the report's
own blocker: round 2 removed "the single blocking question", round 3 reclassified it as "blocks
positioning and store copy, not implementation". Inside the "how to build" frame both edits were
correct — the architecture really was layout-agnostic. A stop mechanism aimed at the wrong question
does not merely miss; it rationalises the right question out of the way.

**Applied**:
- `.claude/commands/research.md` — Phase 3.5 "Viability Verdict" for add-on products: a
  native-parity table with rows taken verbatim from the request, an explicit
  BUILD / DON'T BUILD / CONDITIONAL section, and a no-effect check covering both a no-op design and
  silent duplication.
- `.claude/commands/research.md` — Mode Gate now states that PRDs are implementation, including
  when the request named them up front, and that a MEDIUM-capped load-bearing claim blocks PRD
  authoring.
- `.claude/skills/research-methodology/references/workflow.md` — Rule 1 reframed from
  *Ask-to-Verify* to *Verify-Then-Ask*. When the system is reachable, probing it yourself is
  required first. The cap lifts only if the probe is in the right environment, above the layer
  under test, and discriminating; on overlap the cannot-execute branch wins. This closes the case
  the 2026-04-15 post-mortem left open (what to do when you *can* check) without weakening the
  guard it installed.

**Lessons**: new rule `native-parity-gate` (high), new pattern
`live-probe-over-documentary-research` (high), and `research-before-implement` updated with its
second occurrence.

**Scope of evidence**: one occurrence, one product type, one platform. The parity table is
mechanical for any host platform, but its usefulness beyond browser extensions is untested — the
breadth of `applies-to` is a hypothesis until a second instance lands.

### 2026-07-28 - PRD-009 refinement: the fix loop is the main defect source

**Trigger**: `/create-prd --refine` plus five `/pizdej` rounds on PRD-009. Six of the findings in
rounds 2–5 were defects introduced by the immediately preceding fix pass — the majority of everything
found after round 1.

**Lesson updated** (no new artifact — `rules/fix-is-unverified-content.md` already covered the
mechanism; this session supplied the scale and one missing distinction):

| Added | Why |
|---|---|
| **Mechanical green is not semantic green** | The document's mechanical invariants — row counts, criterion-to-manifest parity, `validate_dependencies.py`, grep-collision checks — were run after every fix pass and passed every time, including before all four rounds that returned fix-introduced defects. Zero of the six were mechanically detectable |
| **Interaction-surface sweep** | For each fix, read the sections its new text cites and the sections stating the rule it changed. This is where contradictions live |
| **Grep every term the fix introduces** | Exactly one hit means the fix invented a mechanism and defined it nowhere (`apply queue`, caught this way one round late) |
| **Severity, not count, is the convergence signal** | The loop went 7 → 4 → 3 → 4 findings while severity went 2×high → 2×high → 1×high → 0×high. Counting would have read the final round as a stall |
| **What already works** | Naming the fix's changed areas in the re-dispatch tail caught all six. Validated at n=6; the highest-yield line in the rule |

**Applied 2026-07-31** (approved): the `/pizdej` Step 5 amendment above, plus a stopping rule the
operator asked for — they could not tell how many rounds a subject needs and had to run on intuition.

| Change | File |
|---|---|
| **When to Stop Re-Verifying** — four-row table keyed on highest open severity × finding origin. Loop ends when nothing is `high` and every remaining item is `fix-introduced`, i.e. when further rounds would mostly review edits made to satisfy the round before | `.claude/skills/verification/SKILL.md` |
| `origin: pre-existing \| fix-introduced` per finding, required from round 2 when the dispatch names what the fix changed | contract, same file |
| `nits` array — `findings` carries `high`/`medium` only, so a round of three typos stops reading like a round of three problems | contract, same file |
| Report floor + `origin` instruction | `.claude/agents/quality/evaluator.md` |
| Fixed round caps replaced with a pointer to the table | `/pizdej`, `/watch`, `/hypothesis` (both loops), `/research`, `/ship` GATE 2 |

`/ship`'s two caps (`:92` prd-validator, `:142` code auto-fix) deliberately left alone — different
loops with different agents, not exercised in this instance. Both later gained an explicit failure
response, which they lacked entirely.

**Reviewed 2026-07-31, five rounds, 20 findings, ended on row 3** — the stopping rule's first use was reviewing the
stopping rule. Full record: `product/review/2026-07-31_framework-stopping-rule-pizdej.md`. Round 1: 2 high (a `hypothesis.md` loop never migrated while the docs claimed it was;
`PROCEED` defined so a medium-only round could skip the table entirely). Round 2: 0 high, 3
pre-existing medium, so row 2 applied and the loop continued rather than stopping at a number — and
that continuation produced round 3's `high`. Rounds 3 and 4 were row 1 again (round 3 mixed —
2 fix-introduced, 1 pre-existing; round 4 entirely fix-introduced), finding defects in the
bookkeeping rather than the mechanism. Round 5 was the first row 3 — no `high`, every finding
traceable to the round-4 patch — and ended the loop.

Corrections worth carrying: the "Fixed round caps replaced" claim above was an **overclaim** when
first written — `hypothesis.md` has two evaluator loops and only the `new` one was migrated; the
`validate` one still hardcoded `max 2` until `b2c01e6`. Both are migrated now, and `/research`
Phase 4 ("re-check once") was migrated with them. Separately, the v3 sweep found residue in five
places inside `summary-report.md` when the finding named two, and live `Reflection Gate` weights
inside `cognitive-bias-detector`, which loads on every research and product workflow.

`ODI` deliberately survives in `ajtbd-methodology`, `research-methodology` and
`ad-generation-methodology`: that is Strategyn's job-prioritization formula, not the removed
verification scoring. A future cleanup grepping the acronym would break live product methodology.

### 2026-07-25 - First live /watch run: three lessons from shipping and running PRD-007

**Trigger**: PRD-007 (`/watch`) shipped, then ran for real across 6 competitors. Both the ship and the run produced defects worth keeping.

**Lessons created**:

| Artifact | Type | Core insight |
|---|---|---|
| `patterns/pointers-not-conclusions.md` | Success Pattern | An evaluator handed the generator's compliance map answers "is this account consistent?", not "does the work meet the spec?". Two seeded passes returned PROCEED; one independent pass on the same unchanged diff returned FIX with 3 findings |
| `rules/completeness-not-presence.md` | Prevention Rule | Structural checks verify a section exists, not that it is filled. Job cards were compressed in 4 of 6 sections while every grep passed |
| `rules/fix-is-unverified-content.md` | Prevention Rule | A fix arrives labeled as a correction and inherits the review's trust; it is written in the finding's narrow frame, so whole-document invariants get dropped in the patch |

**Applied directly** (user-approved during the session, commit `8f20543`):
- Field-level completeness enforcement in `.claude/commands/watch.md` step 7 and `references/competitor-watch.md` fill rules
- Source-travels-with-the-claim in `.claude/skills/competitive-monitoring/SKILL.md` and the template's fill rules
- `/watch` step 4 records artifact age; step 5 excludes non-consumption alternatives, carries source hazards into the fan-out brief, and discloses a survivorship hole when no dead competitor is confirmed

**Applied separately** (commit `f8f0127`): documentation mentions no longer counted as dependencies in `scripts/validate_dependencies.py`, and the pre-commit hook now regenerates `.claude/dependency-graph.json`. The cache had been stale since 2026-06-11, making `blast_radius.py --changed` a silent no-op and manufacturing 9 phantom circular-dependency warnings.

**Awaiting approval** (proposed skill diffs inside the three artifacts, not applied):
- `verification` skill — Evidence Gate row for "all sections present"
- `.claude/commands/pizdej.md` Step 5 — treat the fix as unverified content
- `.claude/commands/ship.md` Phase 7 — stop passing the Compliance Map as fact; note that a PROCEED there is not a substitute for an independent `/pizdej`

**Harness assumption retired**: `docs/harness-assumptions.md` — "Evaluator JSON contract" moved UNTESTED → ACTIVE (contract held on 4 of 4 dispatches, including 2 resumed mid-transcript).

---

### 2026-07-19 - Anti-Goodhart verification + model-downgrade ritual + /learn manual gate

**Trigger**: Analysis of Poetiq "Benchmarks Are Dead" (report:
`product/research/2026-07-18_benchmarks-are-dead_framework-analysis.md`)

**Problem Identified**: (1) Generator and evaluator read the same static lens
checklists — criteria known in advance can be optimized against (Goodhart);
(2) model-tier assignments were a one-off manual decision with no re-test
ritual; (3) /learn permitted direct methodology edits — a self-improvement
loop without an external quality signal drifts.

**Changes**:

| File | Change |
|------|--------|
| `.claude/skills/verification/SKILL.md` | New "Blind Criteria Derivation (anti-Goodhart)" section: evaluator derives checks from spec BEFORE reading the work; lens checklist = floor |
| `.claude/agents/quality/evaluator.md` | Process step 2 "Derive criteria blind" inserted |
| `.claude/commands/hypothesis.md` | `validate` evaluator prompt: re-derive falsification evidence from the hypothesis statement before reading recorded criteria; divergence = finding |
| `docs/harness-assumptions.md` | Ritual now has two test types (component-disable + model-downgrade); new UNTESTED rows (opus tier, blind derivation); /think retired row annotated with v2 revival |
| `.claude/commands/learn.md` + `.claude/skills/lessons-learned/SKILL.md` | Step 4.5: methodology changes to `.claude/` are rendered as `## Proposed skill diff` in the lesson artifact — propose, never auto-apply |

### 2026-01-15 - Learning: Wizard Data Loss Retrospective Integration

**Trigger**: `/research` analysis of retrospective from wizard data loss fix

**Problem Identified**: Two systemic gaps in verification workflow:
1. No "blast radius" analysis — /verify passed but missed secondary callers
2. No "trace data through ALL code paths" protocol — 40 min wasted on wrong direction

**Root Cause Analysis (5 Whys)**:
1. /verify only checked files explicitly changed
2. Didn't grep for all usages of modified functions
3. Verification focused on "does fix work" not "what else uses this"
4. No systematic "trace ALL callers" requirement
5. **Root**: Missing blast radius check in verification workflow

**Confidence Drop**: 99% → 75% after /pizdej found additional bug post-completion

**Artifacts Created**:

| Type | Name | Purpose |
|------|------|---------|
| Skill | [trace-data-flow](../.claude/skills/dev-workflow/references/trace-data-flow.md) | Systematic protocol for tracing data through ALL code paths (merged into the `dev-workflow` hub by PRD-020) |
| Prevention Rule | [grep-all-callers](../product/lessons/rules/grep-all-callers.md) | Verify ALL callers before claiming fix |
| Prevention Rule | [diagnose-shared-code](../product/lessons/rules/diagnose-shared-code.md) | "X works, Y doesn't" → data storage problem |
| Success Pattern | [deferred-operation-context](../product/lessons/patterns/deferred-operation-context.md) | Store deferred context in DB (JSONB) |

**Commands/Skills Updated**:

| File | Change |
|------|--------|
| `.claude/commands/verify.md` | Added Step 6: Blast Radius Check (renumbered subsequent steps) |
| `.claude/commands/pizdej.md` | Added question 7: "What OTHER code calls functions I modified?" |
| `.claude/skills/self-honesty-check/SKILL.md` | Added question 7: "Did I trace data through ALL code paths?" |
| `.claude/agents/development/bug-fixer.md` | Added "Works Here, Not There" heuristic + trace-data-flow reference |
| `CLAUDE.md` | Updated skill count (35), added trace-data-flow to Knowledge Skills |
| `product/lessons/INDEX.md` | Added 3 new entries, updated stats, methodology evolution |

**Key Insight**:

```
Verification that doesn't check blast radius is incomplete.
Must grep ALL callers of modified functions before claiming "fixed".
```

**Diagnostic Heuristic Added**:

```
User says "X works, Y doesn't" + same underlying code
→ Problem is in DATA STORAGE between steps, not the shared code
```

**System Totals After Changes**:
- 35 skills (was 34)
- 8 prevention rules (was 6)
- 4 success patterns (was 3)

---

### 2026-01-15 - Fix: Skills vs Lessons Architecture Separation

**Trigger**: `/pizdej` found coupling between skills and lessons

**Problem Identified**: `common-patterns/SKILL.md` referenced `product/lessons/rules/preflight-checklist.md`, breaking the principle that skills must be self-contained.

**Root Cause Analysis**:
1. Skills were allowed to reference lessons
2. No explicit rule against this coupling
3. Lessons are for human documentation, not AI consumption
4. AI system must be independent and work in any project

**Changes Made**:

| File | Change |
|------|--------|
| `.claude/skills/pre-task-checklist/SKILL.md` | UPDATED - made self-contained (removed external dependencies) |
| `.claude/skills/common-patterns/SKILL.md:147` | Removed lesson reference, now references pre-task-checklist skill |
| `CLAUDE.md` | Added "Architecture Rule: Skills vs Lessons Separation" section |

**Architecture Rule Added**:

| System | Purpose | Used By | Direction |
|--------|---------|---------|-----------|
| Skills | AI's working knowledge | AI | AI reads |
| Lessons | Human documentation | User | AI writes, never reads |

**Key Insight**:

```
Skills must be self-contained — never READ from product/lessons/
Commands can WRITE to lessons — /learn, /retro, /validate-campaign
When integrating lessons into AI workflow — extract to skill, don't reference
```

**System Totals**:
- 35 skills (no change - updated existing skill)

---

### 2025-12-30 - Learning: Action Bias in Research Tasks

**Trigger**: `/learn failure` after Task Evolution Tracking research

**Problem**: During `/research` command, agent implemented solution without explicit user request. User asked for research, got research + implementation.

**Root Cause Analysis (5 Whys)**:
1. Agent showed confirmation and started execution
2. ExitPlanMode interpreted as "go implement"
3. No explicit checkpoint between "research done" and "implement?"
4. Command allows implementation but name says "research"
5. **Root**: Missing gate between research output and implementation approval

**Artifacts Created**:

| Type | Name | Purpose |
|------|------|---------|
| Prevention Rule | [research-before-implement](../product/lessons/rules/research-before-implement.md) | Prevent action bias — deliver findings first, implement only on explicit request |

**Command Updated**:

| File | Change |
|------|--------|
| `.claude/commands/research.md` | Added "CRITICAL: Research is READ-ONLY" section |
| `.claude/commands/research.md` | Added "What's Next?" suggestions in Step 6 and Output Format |
| `.claude/commands/research.md` | Added "⛔ STOP HERE" explicit gate |
| `.claude/commands/research.md` | Added quality standard #8: "Stop at report" |

**Key Lesson**:

```
/research → findings → report → STOP
                                  ↓
              User decides: /create-prd | /develop-feature | /doit | /research
```

**Bias Identified**: Action Bias (High risk) — tendency to act rather than observe/report

---

### 2025-12-25 - Learning: Usage Analysis Insights

**Trigger**: `/learn` after analyzing 30-day usage report (Nov 25 - Dec 25, 2025)

**Usage Analysis Key Findings:**

| Metric | Value | Insight |
|--------|-------|---------|
| Total sessions | 110 | High engagement |
| Development sessions (main project) | 75 | Primary project |
| Verification calls (main project) | 0 | **Critical gap** |
| Cache efficiency | 92%+ | Excellent |
| /create-prd → /doit chains | 9 | Good workflow adoption |
| Repeated exploration sessions | 30 | Potential inefficiency |

**Root Cause Analysis:**

The workflow terminates at "code works" rather than "code verified and lessons captured."

**Artifacts Created:**

| Type | Name | Purpose |
|------|------|---------|
| Prevention Rule | [verification-feedback-loop](../product/lessons/rules/verification-feedback-loop.md) | Ensure /verify → /learn after dev tasks |
| Success Pattern | [structured-task-workflow](../product/lessons/patterns/structured-task-workflow.md) | Document effective /create-prd → /doit chain |

**Recommendations from Analysis:**

1. **Use /verify after development tasks** - Target: 50%+ of dev tasks
2. **Reduce repeated exploration** - Use more specific prompts, break large tasks
3. **Adopt unused quality tools** - /challenge, /resolve-tradeoff, tester agent

**System Evolution:**

Before: Workflow ends after code works
After: Complete feedback loop enforced through awareness and rule

**Knowledge Base Updated:**

- `product/lessons/INDEX.md` - Added 2 new entries, updated stats
- `product/lessons/rules/verification-feedback-loop.md` - Created
- `product/lessons/patterns/structured-task-workflow.md` - Created

---

### 2025-12-24 - Learning: Success Patterns from Deep Bias Audit

**Trigger**: `/learn success` after successful Deep Bias Audit fix (94.25% verification score)

**Patterns Extracted:**

| Pattern | Reusability | Key Insight |
|---------|-------------|-------------|
| `consolidation-over-proliferation` | High | TRIZ #7 — 1 consolidated checklist > 4 separate rules |
| `counterargument-research` | High | Always research limitations alongside usage |

**Artifacts Created:**
- `product/lessons/patterns/consolidation-over-proliferation.md`
- `product/lessons/patterns/counterargument-research.md`

**Knowledge Base Updated:**
- INDEX.md: Added 2 patterns, updated stats
- Success Patterns section: Added high-reusability entries

**System Evolution:**
- Before: 4 prevention rules (potential cognitive overload)
- After: 4 rules + 2 success patterns + consolidated preflight-checklist
- Knowledge base now has both "what to avoid" AND "what works"

---

### 2025-12-24 - Deep Bias Audit Fix: Alternative Methodologies & Failure Analysis

**Trigger**: Self-audit revealed Selection Bias, Survivorship Bias, and Confirmation Bias in methodology choices

**Bias Audit Findings Fixed:**

| Bias | Problem | Fix Applied |
|------|---------|-------------|
| Selection Bias | Only chose Category Theory, TRIZ, Cognitive Science | Added TOC (Theory of Constraints) as alternative |
| Confirmation Bias | Only researched when methodologies WORK | Added limitations sections to skills |
| Survivorship Bias | Only studied successful frameworks | Researched agent failure modes, created prevention rules |

**Research Sources Added:**
- TRIZ limitations: ResearchGate, ScienceDirect, PMC
- Self-reflection limitations: arXiv papers on LLM reflection
- Agent failure modes: arXiv:2503.13657 (MAST framework, 41.77% specification, 36.94% coordination)

**New Skill Added:**

| Skill | Purpose | Key Content |
|-------|---------|-------------|
| `bottleneck-analysis` | TOC for AI workflows | Five Focusing Steps, constraint identification |

**Skills Updated:**

| Skill | Update | Key Addition |
|-------|--------|--------------|
| `contradiction-resolver` | Added limitations section | When NOT to use TRIZ, red flags, alternatives |
| `metacognitive-checklist` | Added limitations section | When Self-Reflection Fails, Self-Contrast method |

**Prevention Rules Created (from agent failure research):**

| Rule | Severity | Prevents |
|------|----------|----------|
| `specification-verification` | Critical | 41.77% of agent failures (MAST framework) |
| `coordination-verification` | High | 36.94% of agent failures (handoff protocol) |
| `context-management` | High | Context overflow (summarization strategies) |

**Files Created:**
- `.claude/skills/bottleneck-analysis/SKILL.md` - TOC skill (237 lines)
- `product/lessons/rules/specification-verification.md` - MAST framework rule
- `product/lessons/rules/coordination-verification.md` - Handoff protocol rule
- `product/lessons/rules/context-management.md` - Context management rule

**Files Updated:**
- `.claude/skills/contradiction-resolver/SKILL.md` - Added limitations (lines 240-291)
- `.claude/skills/metacognitive-checklist/SKILL.md` - Added limitations (lines 215-275)
- `product/lessons/INDEX.md` - Added 3 rules, updated methodology evolution

**System Totals After Changes:**
- 16 agents
- 12 commands
- 19 skills (was 18)
- 3 prevention rules in knowledge base

**Key Insight:**
Every methodology has limitations. By explicitly documenting when NOT to use TRIZ/Category Theory/Self-Reflection, we prevent misapplication. Prevention rules from failure research address 78.71% of known agent failure modes.

---

### 2025-12-24 - Continuous Learning System

**Trigger**: Deep Bias Audit revealed missing feedback loop after `/verify`

**Problem Identified:**
- System was static — no mechanism to evolve from experience
- Successes were not captured as reusable patterns
- Failures were not analyzed for prevention rules
- No knowledge base for lessons learned

**Deep Bias Audit Findings:**

| Bias | How It Manifested | Severity |
|------|-------------------|----------|
| Selection Bias | Chose methodologies without evaluating alternatives (TOC, Design Thinking) | HIGH |
| Survivorship Bias | Only analyzed successful frameworks | MEDIUM |
| Confirmation Bias | Sought evidence FOR methodologies, not AGAINST | HIGH |
| System Incompleteness | No closure after /verify — workflow ended without learning | CRITICAL |

**New Command Added:**

| Command | Purpose |
|---------|---------|
| `/learn` | Extract lessons from successes/failures, create artifacts, update methodology |

**New Skill Added:**

| Skill | Purpose | Auto-load Trigger |
|-------|---------|-------------------|
| `lessons-learned` | Templates for patterns, rules, post-mortems | `/learn` command, retrospectives |

**New Knowledge Base Structure:**

```
product/lessons/
├── INDEX.md              # Searchable index
├── patterns/             # Success patterns
├── rules/                # Prevention rules
└── post-mortems/         # Detailed failure analyses
```

**Methodology Enhancement:**

Before:
```
Task → /verify → [END]
```

After:
```
Task → /verify → /learn → Artifact → Updated Methodology → [LOOP]
```

**Files Created:**
- `.claude/commands/learn.md` - Continuous learning workflow
- `.claude/skills/lessons-learned/SKILL.md` - Templates and frameworks
- `product/lessons/INDEX.md` - Knowledge base index
- `product/lessons/patterns/` - Success patterns directory
- `product/lessons/rules/` - Prevention rules directory
- `product/lessons/post-mortems/` - Post-mortem directory

**Files Modified:**
- `CLAUDE.md` - Added Continuous Learning System section, updated counts
- `docs/guidelines-changelog.md` - This entry

**System Totals After Changes:**
- 16 agents
- 12 commands (was 11)
- 18 skills (was 17)
- 1 knowledge base with indexed lessons

**Key Insight:**
A self-improving system requires explicit feedback loops. Without `/learn`, knowledge was trapped in conversations and lost between sessions. Now every verification can feed back into methodology improvement.

---

### 2025-12-24 - Category Theory, TRIZ, and Metacognition Integration

**Research Conducted:**
Comprehensive analysis of methodologies for building self-sufficient AI agent systems:
- Category Theory for agent composition
- TRIZ (Theory of Inventive Problem Solving) for contradiction resolution
- Cognitive science for bias detection and metacognition
- 25+ academic and industry sources (2024-2025)

**New Research Report Created:**
- `data/research/2025-12-24-category-theory-triz-ai-agents.md` (~3000 words)

**New Skills Added (3):**

| Skill | Purpose | Auto-load Trigger |
|-------|---------|-------------------|
| `cognitive-bias-detector` | Detect cognitive biases in research and decisions | Research, JTBD analysis, product decisions |
| `metacognitive-checklist` | Self-assessment framework for task completion | Before completing any significant task |
| `contradiction-resolver` | TRIZ-based trade-off resolution | Strategic decisions, architecture choices |

**New Agents Added (2):**

| Agent | Pattern | Purpose |
|-------|---------|---------|
| `devils-advocate` | Advanced | System 2 critical analysis, find weaknesses |
| `verification-agent` | Advanced | Metacognitive verification before completion |

**Quality Gates Updated:**
- Added new **Reflection Gate (90%)** between Development and Review
- Now 4 gates: Planning (95%) → Development (85%) → Reflection (90%) → Review (80%)
- Reflection Gate criteria: Self-consistency, Grounding, Bias audit, Alternatives, Confidence

**Files Modified:**
- `.claude/skills/common-patterns/SKILL.md` - Added Reflection Gate and full Quality Gates system
- `data/research/2025-12-24-category-theory-triz-ai-agents.md` - Created (research report)
- `.claude/skills/cognitive-bias-detector/SKILL.md` - Created
- `.claude/skills/metacognitive-checklist/SKILL.md` - Created
- `.claude/skills/contradiction-resolver/SKILL.md` - Created
- `.claude/agents/mypersonal/devils-advocate.md` - Created
- `.claude/agents/mypersonal/verification-agent.md` - Created
- `.claude/commands/verify.md` - Created (verification workflow)
- `.claude/commands/challenge.md` - Created (critical analysis workflow)
- `.claude/commands/resolve-tradeoff.md` - Created (TRIZ workflow)
- `.claude/commands/bias-check.md` - Created (bias detection workflow)
- `.claude/commands/develop-feature.md` - Enhanced with Reflection Gate and TRIZ
- `.claude/commands/research.md` - Enhanced with Bias Audit
- `.claude/commands/doit.md` - Enhanced with metacognitive checklist
- `.claude/commands/create-prd.md` - Enhanced with bias detection
- `CLAUDE.md` - Updated with new agents, commands, and skills

**New Commands Added (4):**

| Command | Purpose |
|---------|---------|
| `/verify` | Metacognitive verification workflow |
| `/challenge` | Critical analysis with devils-advocate |
| `/resolve-tradeoff` | TRIZ-based trade-off resolution |
| `/bias-check` | Cognitive bias detection workflow |

**Existing Commands Enhanced:**

| Command | Enhancement |
|---------|-------------|
| `/develop-feature` | Added Reflection Gate (Step 6), TRIZ for trade-offs in planning |
| `/research` | Added Bias Audit (Step 4), Four Forces reality check, confidence calibration |
| `/doit` | Added metacognitive checklist, grounding check, TRIZ for trade-offs |
| `/create-prd` | Added bias audit for assumptions, Four Forces evidence check |

**System Totals After Changes:**
- 16 agents (was 14)
- 11 commands (was 7)
- 17 skills (was 14)

**Key Methodological Insights:**

1. **Category Theory**: Agents as morphisms (transformations), workflows as composition
2. **TRIZ**: Top principles for AI: Segmentation (#1), Feedback (#23), Nested Doll (#7)
3. **Dual Process Theory**: System 1 (creative) + System 2 (verification) agents
4. **Metacognition**: Knowledge → Planning → Evaluation framework
5. **Bias Mitigation**: RAG + multi-agent reflection → 96% hallucination reduction

---

### 2025-12-21 - Team Documentation Update

**Updated:**
- `docs/QUICK_START.md` - Complete rewrite for team use (284 lines)

**What Changed:**
- Removed references to non-existent agents (product-strategist, task-planner)
- Added all 6 commands with examples
- Added all 14 agents organized by category
- Added key concepts: Discovery Phase, Quality Gates, JTBD
- Added typical workflow scenarios
- Added Do's and Don'ts for teams
- Added Troubleshooting section

---

### 2025-12-21 - Repository Reorganization

**New Agents Added:**

| Agent | Purpose | Source |
|-------|---------|--------|
| `refactor-specialist` | Code structure improvement without behavior change | Extracted from a third-party reference |
| `ui-ux-specialist` | Design systems and UI specifications | Extracted from a third-party reference |

**Repository Cleanup:**
- Moved the third-party reference projects out of the repo root
- Updated README.md and CLAUDE.md with new structure

**Files Modified:**
- `.claude/agents/development/refactor-specialist.md` - Created (130 lines, Advanced)
- `.claude/agents/development/ui-ux-specialist.md` - Created (200 lines, Advanced)
- `README.md` - Updated agent table and project structure
- `CLAUDE.md` - Updated structure and activation patterns

**System Totals After Changes:**
- 14 agents (was 12)
- 6 commands
- 10 skills
- Reference implementations preserved in docs/

---

### 2025-12-21 - Audit and Optimization

**Issues Fixed:**

| Issue | File | Fix |
|-------|------|-----|
| Malformed YAML | `doit.md:3` | `Bashfakdir:*)` → `Bash(mkdir:*)`, `Bash(pip:)` → `Bash(pip:*)` |
| Missing skill | `security-checklist/SKILL.md` | Created with OWASP Top 10 + auth patterns |
| Typo | `create-prd.md:107` | `Reccomendations` → `Recommendations` |
| Missing docs | `agent-guides/` | Created development-workflow.md and research-workflow.md |
| Inconsistent agents | Simple agents | Added YAML frontmatter to technical-writer.md and content-strategist.md |
| Wrong model | Simple agents | Changed from haiku to sonnet (user preference) |

**Improvements:**
- `doit.md` fully refactored with clear 4-phase workflow
- Removed references to non-existent files (`@dev-app-rules.md`, `claude_temp folder`)
- Added comprehensive security checklist skill with code examples
- Created workflow guides for development and research commands

**Files Modified:**
- `.claude/commands/doit.md` - Full refactor
- `.claude/commands/create-prd.md` - Typo fix
- `.claude/skills/security-checklist/SKILL.md` - Created
- `.claude/agents/documentation/technical-writer.md` - Added frontmatter
- `.claude/agents/marketing/content-strategist.md` - Added frontmatter
- `docs/agent-guides/development-workflow.md` - Created
- `docs/agent-guides/research-workflow.md` - Created

---

### 2025-12-20 - Initial System Setup

**Created:**
- Development agents: fullstack-developer, code-reviewer (upgraded), tester, frontend-designer
- Research agents: market-analyst (upgraded with Discovery Phase), tech-researcher, product-researcher
- Product agents: product-manager
- Commands: /develop-feature, /research, /review-code, /design-to-code
- Skills (10 total): 4 knowledge + 6 document templates

**Key Design Decisions:**
- All research agents require Discovery Phase before starting
- Quality Gates at 95%/85%/80% thresholds
- JTBD format for all task creation
- Document templates ensure consistent output format

**Patterns Established:**
- Advanced agent pattern for complex workflows (~150+ lines)
- Simple agent pattern for straightforward tasks (~30-40 lines)
- YAML frontmatter with examples for better invocation guidance

---

## Template for New Entries

```markdown
### YYYY-MM-DD - [Brief Description]

**Issue Encountered:**
[What went wrong?]

**Root Cause:**
[Why did it happen?]

**Solution Applied:**
[What was changed?]

**Files Modified:**
- [file1.md] - [change description]

**Prevention Rule Added:**
[New rule or guideline added to prevent recurrence]
```

---

## Recurring Issues Log

Use this section to track issues that keep happening:

| Issue | Frequency | Agent | Status |
|-------|-----------|-------|--------|
| [Example: Agent not asking clarifying questions] | [3x] | [research agents] | [Fixed - added Discovery Phase] |

---

## Successful Patterns

Patterns that work well and should be preserved:

| Pattern | Context | Why It Works |
|---------|---------|--------------|
| Discovery Phase | Research | Ensures right scope and format before starting |
| Quality Gates | Development | Catches issues before PR/merge |
| JTBD Format | Task Creation | Clear user value and acceptance criteria |
| Document Templates | All outputs | Consistent, predictable format |
| Reflection Gate | Task Completion | Self-verification catches errors before review |
| Devils Advocate | Strategic Decisions | Finds blind spots and weak assumptions |
| Metacognitive Checklist | All Deliverables | Separates "know" from "assume" |
| TRIZ Contradiction Matrix | Trade-offs | Structured approach to "X vs Y" problems |
| Dual Process Agents | Complex Tasks | System 1 creates, System 2 verifies |
| Bias Audit | Research/Analysis | Prevents common cognitive traps |
| Continuous Learning | All Tasks | /verify → /learn closes the feedback loop |
| Knowledge Artifacts | Lessons | Patterns and rules persist beyond conversations |
| Structured Task Workflow | Development | /create-prd → /doit produces consistent outcomes |
| Verification Feedback Loop | Development | Complete /verify → /learn after dev tasks |
| Blast Radius Analysis | Bug Fixes | Grep ALL callers before claiming fix |
| Data Storage Heuristic | Debugging | "X works, Y doesn't" → check data storage, not shared code |
| Deferred Context in DB | Async Ops | Store context in JSONB column, not ephemeral storage |

## 2026-08-23 — Lessons from the PRD-010..024 simplification run

| Change | Trigger | Location |
|--------|---------|----------|
| spec-drift-dry-run rule (dry-run AC commands pre-implementation) | 6 of 12 PRDs shipped with unsatisfiable ACs; both evaluator FIX verdicts were spec-side | `product/lessons/rules/spec-drift-dry-run.md` |
| user-scope-mirror-sweep rule (removals must sweep ~/.claude mirrors) | 5 deleted agents remained dispatchable via the user-scope sync mirror | `product/lessons/rules/user-scope-mirror-sweep.md` |
| bracketed-spec-corrections pattern (in-band dated corrections, evaluator-re-verified) | ~30 corrections across the run, all re-verified by fresh evaluators | `product/lessons/patterns/bracketed-spec-corrections.md` |
| file-ownership-contracts pattern (shared-tree parallel implementers) | 010 ∥ 012 in one tree, zero collisions; conflict matrix forced the rest sequential | `product/lessons/patterns/file-ownership-contracts.md` |
| Applied 2026-08-23 after user approval: /ship Phase 3 AC dry-run step; prd-template AC-authoring + removal-sweep rules | see the two rules' "Proposed skill diff" sections | `.claude/commands/ship.md`, `.claude/skills/prd-template/SKILL.md` |
