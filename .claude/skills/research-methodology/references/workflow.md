# Research Workflow

Complete research pipeline with mandatory discovery, parallel execution, breakthrough analysis, and bias audit.

## Pipeline Overview

| Phase | Action | Parallel? |
|-------|--------|-----------|
| 1. Discovery | Ask 3-5 clarifying questions | No |
| 2a. Web Research | Search external sources | Yes (with 2b, 2c) |
| 2b. Codebase Analysis | Analyze existing patterns | Yes (with 2a, 2c) |
| 2c. Documentation Search | Search internal docs | Yes (with 2a, 2b) |
| 3. Aggregation | Combine parallel findings | No |
| 4. Breakthrough Analysis | Challenge assumptions | No |
| 5. Bias Audit | Check for cognitive biases | No |
| 6. Evaluator Check | One `evaluator`, discovery lens (as `/research` Phase 4) | No |
| 7. Report | Generate detailed report | No |

## Mode: RESEARCH ONLY

This workflow operates entirely in RESEARCH mode.

**Allowed**: Search web, read files, ask questions, generate tables, produce reports.
**Prohibited**: Write code, modify files (except report), create implementation plans, make architecture decisions.

## Claim Grounding Rules (FOUNDATIONAL)

These rules apply to EVERY claim before it is passed to the user as research output. They exist because the research pipeline's internal bias audit can be bypassed under time pressure — these rules are positioned earlier so they cannot be.

### Rule 1: Verify-Then-Ask Protocol (for runtime claims)

When a claim is about runtime behavior, first ask: **can I execute the check myself?** If the system is reachable with available tools (browser automation, CLI, HTTP, a local run), running a probe is REQUIRED before falling back to asking. Record the probe's input and output verbatim in the report so it is reproducible.

A probe lifts the MEDIUM cap ONLY if it satisfies all three:

1. **Right environment** — it runs in the environment the claim is about. A probe in your own sandbox says nothing about the user's machine, account, or build.
2. **Above the layer under test** — it enters the system above the layer the claim concerns. A synthetic DOM event cannot test a claim about OS keyboard layout, because it bypasses the very path in question. Having access does not make the probe valid.
3. **Discriminating** — it ends differently under the competing hypotheses. "Does it work at all" confirms nothing.

A probe failing any of the three is evidence that a behavior exists, not evidence for the claim; the cap stays.

When you genuinely cannot execute the check — Claude Code features/flags/settings, IDE state, the user's local environment or hardware (keyboard layout, OS settings), interactive CLI output, or PowerAgents own behavior — confidence is **capped at MEDIUM** until the user is asked to run a specific command and share the output. **When a question falls in both branches, the cannot-execute branch wins**: ask the user, and treat your own probe as supporting evidence only.

**Required form of the ask:**
> "I cannot run `[command]` myself. Please run it and share the output — that is the definitive source for this claim."

**Trigger examples:**
- "Does `/effort max` exist?" → ask user to run `/effort` with no args
- "What does `claude --version` print?" → ask user to run it
- "Is `alwaysThinkingEnabled` still a valid settings key?" → ask user to run `claude config list` or equivalent
- "Does this plugin's slash command work in my setup?" → ask user to run it

**Do NOT** treat subagent documentation searches, web fetches, or doc pages as primary sources for runtime questions. Docs lag, change, or omit features. The running binary is the primary source.

### Rule 2: Source-Silence Is Not Source-Denial

"Source does not mention X" is NOT evidence that "X does not exist". These are radically different epistemic states and must never be collapsed:

| State | Evidence weight | Confidence ceiling |
|-------|-----------------|---------------------|
| Primary source explicitly states "X does not exist" | Strong | HIGH |
| Primary source enumerates all valid options, X is absent | Strong | HIGH |
| Primary source does not mention X | **Weak** | **LOW** |
| Secondary source (blog, doc page) does not mention X | Negligible | LOW |

When a subagent concludes "X does not exist" based on source-silence, the claim is **UNVERIFIED**. Either (a) get a second independent check (different tool, different surface), or (b) invoke Rule 1 and ask the user.

**Failure mode to recognize:** subagent searches documentation → documentation doesn't mention feature → subagent reports "feature doesn't exist". This is the Negative Evidence Fallacy. Confidence about non-existence requires exhaustive enumeration or explicit denial in a primary source.

### Rule 3: Absolute Quantifier Gate (for subagent claims)

When any subagent or research tool returns a claim containing absolute quantifiers — "only", "never", "always", "cannot", "definitively", "impossible", "exclusively" — the claim is **provisional** by default. Do not pass it to the user as a research conclusion without either:

1. A second independent verification (different source, different method), OR
2. A user-executed primary-source test (Rule 1), OR
3. An explicit "UNVERIFIED" label on the claim in the report

Downgrade confidence automatically. A subagent that cites sources is not exempt: citing a source is not the same as exhaustive coverage. Ask: *"did the source explicitly enumerate all cases, or is my subagent generalizing from silence?"*

### Rule 4: Scope-Of-Evidence Check

Before reporting a broad conclusion, verify the evidence scope matches the claim scope:

| Evidence Found | Claim You Can Make | Claim You Cannot Make |
|----------------|---------------------|------------------------|
| "settings.json only accepts low/medium/high" | "settings.json does not support max" | "max doesn't exist anywhere" |
| "API docs don't mention feature Y" | "API docs don't document Y" | "Y is not available" |
| "Package X has no release since 2023" | "No releases since 2023" | "Package is unmaintained" |

A narrow finding does not license a broad conclusion. This is the scope-generalization error — flag it explicitly in aggregation.

### Rule 5: Introspective Research Routing

Questions about Claude Code's own features, PowerAgents' own behavior, or the AI's runtime environment are **introspective** — they are not market/tech/product research. They belong in a different track:

1. Read existing command/skill/agent files for references to the feature
2. Ask the user to run the command and share output (Rule 1)
3. At most, a single targeted web fetch for official docs
4. Do NOT dispatch a multi-phase research pipeline for a binary fact-check

If a user asks an introspective question via `/research`, explicitly acknowledge the mismatch and propose the lighter-weight path before proceeding.

## Phase 1: Discovery Protocol

Ask the clarifying questions below before researching — without them collection has no focus.

### Required Discovery Questions

#### 1. Goal & Decision
- What **decision** will this research inform?
- What happens if you make the **wrong** decision?
- What's your current **hypothesis** (if any)?

#### 2. Constraints

| Constraint Type | Question |
|-----------------|----------|
| Budget | How much can you spend? ($/month, one-time) |
| Timeline | When must this be decided/implemented? |
| Team | Who will implement? What skills available? |
| Tech Stack | What existing systems must it integrate with? |
| Scale | How many users/requests/data volume? |
| Compliance | GDPR, SOC2, HIPAA, other requirements? |

#### 3. Scope
- Geographic focus? (Global/US/Europe/specific)
- Industry segment? (Broad or specific niche)
- Depth? (Quick overview or deep analysis)

#### 4. Known Context
- Specific competitors/technologies to include or exclude?
- What have you already tried or ruled out?

#### 5. Success Criteria
- How will you know the research was useful?
- What format works best? (Executive summary / Comparison table / Deep-dive)

**Gate**: If constraints unclear, push back. Without budget/timeline/team constraints, recommendations will not be actionable.

## Phase 2: Parallel Research Dispatch

Identify 2-3 independent research dimensions and dispatch ALL in a SINGLE message:

| Dimension | Agent Type | Focus |
|-----------|------------|-------|
| Web Research | `researcher` | External sources, competitors, trends |
| Codebase Analysis | `researcher` | Existing patterns, constraints, dependencies |
| Documentation | `researcher` | Internal docs, requirements, specs |

## Phase 3: Aggregation

After all parallel agents return, create unified findings table:

| Dimension | Key Findings | Confidence | Sources |
|-----------|--------------|------------|---------|
| Web | [findings] | H/M/L | [links] |
| Codebase | [findings] | H/M/L | [files] |
| Docs | [findings] | H/M/L | [refs] |

Identify:
- **Convergent findings** (appear in 2+ dimensions) — boost to HIGH confidence
- **Divergent findings** (conflict between sources) — resolve using priority below
- **Gaps** (what we did not find) — flag as limitations

### Conflict Resolution Rules

When research dimensions produce contradictory findings, apply in priority order:

1. **Convergence** — Finding supported by 2+ independent sources beats single-source finding
2. **Source primacy** — Primary sources (official docs, SEC filings, direct data) override secondary analysis
3. **Recency** — Newer data wins for market/tech topics (see freshness requirements in `research-methodology`)
4. **Specificity** — "Revenue grew 23% YoY (10-K filing)" beats "revenue grew significantly (blog post)"
5. **Present both** — When priority rules don't resolve, show both perspectives with confidence levels and let the user decide

Priority order matters: convergence from multiple independent sources (rule 1) generally outweighs a single source's authority (rule 2). Exception: hard primary data (SEC filings, official disclosures, direct measurements) is not overridden by journalistic convergence — two blog posts agreeing on a revenue figure doesn't beat the 10-K.

## Phase 4: Breakthrough Analysis

After gathering facts, challenge assumptions to find non-obvious insights.

### Constraint Inversion

For each major constraint:

| Constraint | Standard Response | What if we **inverted** it? |
|------------|-------------------|----------------------------|
| "Limited budget" | Choose cheaper option | What if spending more saved time? |
| "Need fast delivery" | Skip features | What if slower was better? |
| "Must use existing stack" | Limit options | What if migration was cheaper? |

### Hidden Assumptions Excavation

Ask 5 "What if?" questions:

1. **What if the opposite were true?** -- Current assumption vs. opposite, evidence for opposite
2. **What if the constraint is wrong?** -- Does user have more flexibility?
3. **What if this problem doesn't need solving?** -- Is there a higher-level solution?
4. **What if the best players are doing it differently?** -- How do top 1% solve this?
5. **What would 10x the constraint require?** -- 10x smaller budget, 10x faster timeline -- often reveals creative solutions

### Counter-Evidence Search

Before finalizing ANY recommendation:

| My Conclusion | Counter-Evidence Searched | What I Found |
|---------------|---------------------------|--------------|
| [Conclusion 1] | "[opposite view] [topic]" | [findings] |
| [Conclusion 2] | "problems with [recommendation]" | [findings] |

**Conclusion strength after counter-evidence**: Stronger/Weaker/Unchanged
**Adjustments made**: [if any]

### Framework Contradiction Handling

When combined frameworks suggest different conclusions, the contradiction itself is often the most valuable finding. Don't resolve it away — present both sides with evidence.

**General principle:** Contradictions reveal tensions the user hasn't considered. Present:
1. What each framework concludes (with evidence)
2. Why they disagree (different lens on same data)
3. Which framework is more relevant to the user's specific decision

**Examples of productive contradictions:**
- TAM says "big market" + Porter's says "unattractive" → Size ≠ profitability. Large but structurally challenging.
- JTBD shows strong pull + SWOT shows capability gap → Opportunity exists but execution risk is high.
- Tech Radar says "Adopt" + SWOT shows team lacks skills → Timeline decision: invest in training or start with Trial scope.

Do NOT flatten these into a single "recommendation." The user needs to see the tension to make an informed decision.

## Phase 5: Bias Audit

Apply cognitive-bias-detector skill. Key biases to check:

| Bias | Check | Risk |
|------|-------|------|
| Survivorship | Did we only look at successes? | Ignoring failures |
| Confirmation | Did we seek disconfirming evidence? | Echo chamber |
| Selection | Is our sample representative? | Skewed conclusions |
| Anchoring | Did first data point dominate? | Narrow analysis |
| Availability | Are we overweighting recent/vivid examples? | Recency bias |
| **Negative Evidence** | Did we treat "source doesn't mention X" as "X doesn't exist"? | Scope generalization (see Claim Grounding Rule 2) |

**Counter-Evidence Search**: What would prove conclusions wrong? Did we actively look?

### Claim Grounding Checklist (MANDATORY — do not skip)

Run this checklist on every conclusion before report generation. A missing checkmark blocks the report.

- [ ] **Rule 1 applied**: any runtime/introspective claim either verified by user-executed command OR labeled MEDIUM confidence max
- [ ] **Rule 2 applied**: no conclusion about non-existence is grounded solely in source-silence
- [ ] **Rule 3 applied**: any subagent claim with absolute quantifiers either independently verified OR labeled UNVERIFIED
- [ ] **Rule 4 applied**: conclusion scope matches evidence scope (no narrow-to-broad generalization)
- [ ] **Rule 5 applied**: if this was an introspective question, confirmed user verification was requested

If any box is unchecked, stop the pipeline and fix before continuing. This is a **positional gate** — passing it is a prerequisite for Phase 6.

## Phase 6: Evaluator Check

One `evaluator` dispatch, discovery lens, as in `/research` Phase 4. It checks the report against these criteria:

| Criterion | Check |
|-----------|-------|
| All discovery questions addressed | |
| Sources cited and dated | |
| Findings supported by evidence | |
| Recommendations are actionable | |
| Limitations acknowledged | |
| Output matches requested format | |
| Bias audit completed | |
| Confidence calibrated | |

**Confidence Calibration**:
- Original confidence: [HIGH | MEDIUM | LOW]
- After bias audit: [HIGH | MEDIUM | LOW]
- Reason for adjustment: [if any]

## Agent Selection

| Keywords in request | Agent | Focus |
|---------------------|-------|-------|
| market, competitor, pricing, trends; technology, library, framework, architecture; user, feature, JTBD, persona, validation | researcher | Competitive landscape, technical evaluation, or user needs — per `--type` (market / tech / product) |
| Mixed or unclear | Ask user | Clarify before proceeding |

## Report Requirements

Research reports include:
- Detailed findings with evidence and sources (not just bullet points)
- Data, statistics, comparisons
- Analysis of alternatives considered
- Limitations and gaps
- Confidence calibration

Reports must NOT be:
- Action plans or implementation steps
- Brief summaries asking "what to do next"
- Recommendations without supporting evidence

Save to: `product/research/YYYY-MM-DD_[topic-slug].md`

## When Research is Overkill

Skip formal research when the user's request contains an explicit scope limiter AND the question has a single verifiable answer:
- User says "just a quick answer" / "don't go deep" / "just check" — answer directly, offer to go deeper
- Question is answerable from a single authoritative source (e.g., "what's the latest React version?") — just look it up
- Decision is easily reversible (< 1 day to undo) and user signals low stakes — decide and iterate

**Key distinction:** If ANY strategic dimension exists (competitors, trade-offs, user needs), run the full pipeline regardless of phrasing. The Discovery Phase mandate (Phase 1) is the default; this section is the narrow exception for factual lookups.

**Introspective questions are NOT "overkill skip" territory — they are a different track.** Questions about Claude Code features, PowerAgents behavior, or the AI's runtime environment are routed by Claim Grounding Rule 5, not by this overkill section. Skipping here means "answer directly with full confidence"; introspective questions require Rule 1 (ask the user to verify) even when skipped from the pipeline.
