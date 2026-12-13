# Research Segment Methodology

Framework for generating testable AJTBD hypotheses through web research and AI simulation.

> **EPISTEMOLOGICAL LIMITS**
>
> AI cannot **experience** jobs — only analyze patterns.
> All conclusions from this methodology are HYPOTHESES requiring validation with real people.

## Fundamental Limitations

| AI can | AI cannot |
|--------|-----------|
| Pattern-match from online discussions | Experience user emotions |
| Structure findings by AJTBD | Discover truly hidden jobs |
| Prioritize what to research | Replace real interviews |
| Generate validation questions | Provide actionable insights directly |

### Safe Use Cases

| Use Case | Why safe |
|----------|----------|
| Brainstorming hypotheses | Ideas for research, not solutions |
| Interview preparation | Questions, not answers |
| Research scoping | Areas to study |
| Interviewer training | Practice, not data |

### Unsafe Use Cases

| Use Case | Why dangerous |
|----------|---------------|
| Designing marketing campaigns | Risk of wrong emotional angles |
| Product roadmap decisions | Risk of features for non-existent jobs |
| Prioritization without validation | Self-fulfilling prophecy |

## Input Requirements

Before starting you need:

```
1. **Product Area**: What product/feature are we researching?
   > Example: "gift recommendation app"

2. **Target Segment**: Who are we researching?
   > Example: "busy parents buying gifts for children"

3. **Research Parameters**:
   - Count: How many personas (default: 3)
   - Depth: quick | standard | deep
   - Language: en
   - Marketing output: yes/no
```

If product area or segment is missing, return and name what is missing — personas built on a guessed segment produce hypotheses about the wrong people.

## Phases

Web Research → Persona Synthesis → Self-Interview → Hypothesis Extraction → Validation Priority → Output

## Key Principles

| # | Principle | Description |
|---|-----------|-------------|
| 1 | **Evidence Over Imagination** | Each persona element must trace to a source |
| 2 | **Transparent Uncertainty** | Always indicate source type `[R/P/E/S]` |
| 3 | **Validation-First** | Output is validation plan, not actionable insights |
| 4 | **Honest Framing** | Call hypotheses hypotheses, not conclusions |
| 5 | **Budget Gates** | Don't spend marketing budget without validation |

## Differences from Standard AJTBD

| Aspect | Standard AJTBD | Research Segment |
|--------|----------------|------------------|
| Data source | Real interviews | Web research + simulation |
| Personas | Based on experience | Based on internet quotes |
| Confidence | High (primary data) | Variable (secondary data) |
| Goal | Understand users | Generate hypotheses for validation |
| Output | Job cards | Prioritized hypotheses + validation plan |

## Web Research Strategy

### Source Hierarchy

| Priority | Source Type | Weight | Examples |
|----------|-------------|--------|----------|
| 1 | User-generated content | HIGH | Reddit, forums, reviews, comments |
| 2 | Q&A platforms | HIGH | Quora, StackExchange |
| 3 | Product reviews | MEDIUM | Trustpilot, G2, ProductHunt, App Store |
| 4 | User blogs | MEDIUM | Personal blogs, Medium |
| 5 | Professional reviews | MEDIUM | Tech blogs, YouTube reviews |
| 6 | Marketing materials | LOW | Landing pages, case studies, press releases |

### Search Query Templates

**For pains (Push):**
```
[product] + "frustrated" | "annoying" | "hate" | "worst"
[product] + reddit | forum + "problem"
[segment] + "struggling with" | "tired of" + [product area]
[product] + "switched from" | "stopped using"
```

**For desires (Pull):**
```
[product] + "love" | "finally" | "game changer"
[product] + "best" | "recommend" | "worth it"
[segment] + "looking for" | "need help with"
```

**For fears (Anxiety):**
```
[product] + "worried about" | "concerned"
[product] + "is it safe" | "can I trust"
[segment] + "afraid to" + [product area]
```

**For habits (Habit):**
```
[product] + "always used" | "never tried anything else"
[segment] + "usually" | "typically" + [product area]
"why I still use" + [product]
```

### Source Quality Criteria

A source is quality if it:
- [ ] Contains direct user quotes
- [ ] Points to specific situations/contexts
- [ ] Describes emotions or consequences
- [ ] Is recent (< 12 months preferred)
- [ ] Is not advertising or sponsored content

### Source Record

Document for each source:

```yaml
source:
  url: [URL]
  type: [user-generated | review | blog | marketing]
  weight: [HIGH | MEDIUM | LOW]
  date: [if known]

quotes:
  - text: "[direct quote]"
    category: [pain | desire | habit | anxiety | solution]
    confidence: [high | medium | low]

signals:
  demographic: "[signal]"
  behavioral: "[pattern]"
```

### Sufficiency Criteria

- `quick`: 1-2 sources, 3+ quotes
- `standard`: 3-5 sources, 8+ quotes
- `deep`: 7+ sources, 15+ quotes

## Persona Synthesis Rules

### Required Elements

Each persona MUST have:

| Element | Minimum | Source |
|---------|---------|--------|
| Demographic patterns | 2 signals | Multiple sources |
| Direct quotes | 2+ quotes | Real statements |
| Pain description | 1+ | With evidence |
| Current solution | 1+ | Real usage |
| Emotional context | 1+ | Quote or pattern |

### Archetype Types

When creating personas, use contrasting archetypes:

| Archetype | Characteristic | Typical Pattern |
|-----------|----------------|-----------------|
| **The Frustrated Veteran** | Experienced, disappointed | High Push, low Anxiety |
| **The Anxious Newcomer** | Beginner, uncertain | High Pull, high Anxiety |
| **The Practical Optimizer** | Rational, seeks efficiency | High Pull, low Habit |
| **The Reluctant Changer** | Used to current, resists | High Habit, low Push |
| **The Overwhelmed User** | Overloaded with options, doesn't know what to choose | Mixed forces |

### Extrapolation

When data is incomplete, extrapolation is allowed:

**Allowed to extrapolate:**
- Demographics from statement context
- Frequency from product type
- Related jobs from mentioned ones

**Cannot extrapolate:**
- Specific importance/satisfaction numbers without basis
- Emotions without emotional markers in text
- Higher-level jobs without hints

**Extrapolation rules:**
1. Always mark `[E]` (Extrapolated)
2. Explain logical basis
3. Count it against the evidence level (see Evidence Level)
4. Note in limitations

### Persona Profile Template

For each persona: choose a contrasting archetype based on found patterns, link every element to a source, generate the AJTBD profile as a hypothesis.

```yaml
# Persona: [Name] — "[Archetype]"

## Identity
name: [Name in segment's language]
archetype: "[Archetype name]"
inspired_by: "[URL or pattern description]"

## Demographics (from patterns)
age_range: [X-Y]
occupation: [type]
situation: [life context]

## Evidence Base
quotes:
  - "[quote 1]"
  - "[quote 2]"
sources: [URLs]
confidence: [High/Medium/Low]

## AJTBD Profile (hypothesis)

> Use `ajtbd-methodology` skill for all job elements and Four Forces structure.

main_job:
  [all 10 elements from ajtbd-methodology]
  importance: [1-10] + reasoning
  satisfaction: [1-10] + reasoning

four_forces:
  [apply Four Forces from ajtbd-methodology with H/M/L + evidence]

hidden_jobs:
  - job: "[hidden job]"
    confidence: [high | medium | low]
    evidence: "[what indicates]"
```

## Self-Interview Protocol

### Dual-Role Guidelines

**AI as Interviewer:**
- Strictly follow `ajtbd-methodology`
- Probe deeper on research-backed elements
- Ask clarifying questions even if you "know" the answer
- Behave as with a real respondent

**AI as Persona:**
- Stay within research evidence bounds
- Don't add details without evidence
- Mark when answer is from extrapolation
- Maintain realistic uncertainty
- Sometimes answer "I don't know" or "hard to say"

### Source Tags

Each persona answer must have a tag:

| Tag | Meaning | Effect on Evidence Level |
|-----|---------|--------------------------|
| `[R]` | Research-backed | Raises it (direct evidence) |
| `[P]` | Pattern-based | Raises it (multiple sources indicate) |
| `[E]` | Extrapolated | Lowers it (logical inference) |
| `[S]` | Speculative | Lowers it most (assumption) |

### Built-in Realism

To increase self-interview realism:

1. **Incomplete answers**: First answer is rarely complete
2. **Contradictions**: Allow minor contradictions as in real interviews
3. **Tangents**: Sometimes mention related topics
4. **Uncertainty**: "Probably...", "I think...", "Hard to say exactly"
5. **Emotional markers**: Reflect frustration/excitement where appropriate

### Transcript Structure

```markdown
# Self-Interview: [Name]

**Date**: YYYY-MM-DD
**Persona**: [Name] — [Archetype]
**Base Confidence**: [High/Medium/Low]

## Evidence Foundation
- Sources: [N]
- Direct quotes: [N]
- Extrapolation %: [X]%

## Interview Transcript

### Introduction
[INTERVIEWER]: [Greeting per AJTBD guide]
[PERSONA]: [Answer] [R/P/E/S]

### Qualifying
[Standard questions + answers with tags]

### Job Navigation
[Main job identification]

### Deep Examination
[All 10+ elements with source tags]

### Job Graph Exploration
[Previous/Following jobs]

## Extracted Job Card
[Full card with metrics]

## Data Quality
| Element | Source Type | Confidence |
|---------|-------------|------------|
| [X] | [R/P/E/S] | [high/medium/low] |
```

## Evidence & Opportunity Scoring

### Evidence Level

Grade each hypothesis by the evidence it carries, and cite it:

| Level | What puts a hypothesis here |
|-------|-----------------------------|
| Strong | Direct user quotes from 3+ independent sources, consistent across most personas, job elements and Four Forces covered |
| Moderate | Direct quotes from 1–2 sources, or a pattern consistent across personas; some job elements missing |
| Mixed | Supporting and contradicting evidence both present |
| Weak | Mostly `[E]` extrapolated answers, few or no direct quotes |
| Minimal | `[S]` speculative answers only |

### ODI Opportunity Score (for Job Prioritization)

In addition to the evidence level, calculate ODI Opportunity for each job. Formula and classes: `ajtbd-methodology` -> Algorithm 2.

| Class | Validation Priority |
|-------|---------------------|
| EXTREME | Validate FIRST — highest ROI potential |
| HIGH | Include in first validation sprint |
| MODERATE | Second-tier validation |
| LOW | Backlog unless evidence strengthens |

### Combined Prioritization

```markdown
| Hypothesis | Evidence Level | Opp Score | Combined Priority |
|------------|----------------|-----------|-------------------|
| H-1 | [Strong…Minimal] | [calc] | [CRITICAL/HIGH/MEDIUM/LOW/SPECULATIVE] |

### Priority Rules
- Strong/Moderate evidence + High Opp → VALIDATE IMMEDIATELY
- Strong/Moderate evidence + Low Opp → DEPRIORITIZE (well-served)
- Mixed evidence + any Opp → INVESTIGATE MORE — resolve the contradiction before ranking
- Weak/Minimal evidence + High Opp → INVESTIGATE MORE (potential gold)
- Weak/Minimal evidence + Low Opp → SKIP
```

### Interpretation: Validation Priority (NOT Confidence!)

> **IMPORTANT**: This is validation priority, NOT confidence in correctness!
> Even a "Strong evidence" hypothesis requires verification with real people.

| Evidence Level | Validation Priority | Action | Max Budget Before Validation |
|----------------|---------------------|--------|------------------------------|
| Strong | CRITICAL | Validate FIRST | $0 — only after interviews |
| Moderate | HIGH | Include in nearest sprint | $100 A/B test |
| Mixed | MEDIUM | Ongoing research | $50 test |
| Weak | LOW | Backlog | $0 |
| Minimal | SPECULATIVE | Ignore until data available | $0 |

## Decision Gates

### For Product Roadmap

| Decision | Requirements Before Making |
|----------|---------------------------|
| Add feature | 3+ real interviews confirm job |
| Prioritize | Validation Priority + real data |
| Remove feature | 3+ interviews show job doesn't exist |
| Pivot | Multiple interviews + disconfirming evidence |

### For Marketing Spend

| Budget | Required Validation Level |
|--------|---------------------------|
| $0-100 | A/B test without interviews OK |
| $100-500 | 1-2 interviews confirm |
| $500-2000 | 3+ interviews + test campaign |
| $2000+ | Full validation + positive test results |

### For Messaging

| Messaging Type | When Safe to Use |
|----------------|------------------|
| Exploratory A/B | Immediately (small budget) |
| Landing page | After 2+ interviews |
| Paid ads | After 3+ interviews + A/B test |
| Brand messaging | After full validation |

## Bias Mitigation

> Apply `cognitive-bias-detector` skill for full bias checklist.

### Biases Specific to Self-Interviews

| Bias | Risk | Mitigation |
|------|------|------------|
| **Echo Chamber** | AI agrees with itself | Inject skepticism, look for disconfirming |
| **Coherence Inflation** | Too neat answers | Force "it's complicated" moments |
| **Complexity Reduction** | Oversimplifying reality | Require nuance |
| **Confirmation Bias** | See what we want to see | Explicit bias check phase |
| **Availability Bias** | Overweight loud voices | Check for silent majority |

### Pre-Finalization Checklist

- [ ] All personas have source citations
- [ ] Evidence levels are justified
- [ ] Limitations documented
- [ ] Validation plan is specific
- [ ] Marketing angles (if requested) are evidence-based
- [ ] Disconfirming evidence was searched for
- [ ] Bias audit completed

## Output

### Structured Data Mode (`/hypothesis new`)

When dispatched by `/hypothesis new`, do NOT produce the full report. Return
compact structured data only: falsifiable statement ("We believe X / we'll
learn via Y / we're wrong if Z"), evidence basis (source refs), `metric`,
`success_criteria`, `kill_criteria`, `channel`. The orchestrator writes the
H-file per `doc-templates` `references/hypothesis.md`. The full-report
template (Read instruction below) applies to the `/research-segment` flow.

Before producing a `/research-segment` report, Read `.claude/skills/doc-templates/references/hypothesis-report.md` for the exact structure.

### Output Files (`/research-segment`)

**Always generate:**

1. **Hypothesis Files** → `product/hypotheses/H-NNN_[hypothesis-slug].md` —
   one file per top-priority hypothesis, per the contract in `doc-templates`
   `references/hypothesis.md` (NNN = highest existing + 1)
2. **Research Evidence** → `product/research/segments/YYYY-MM-DD_[segment]_research.md`
3. **Self-Interview Transcripts** → `product/auto-interviews/`
4. **Validation Plan** (included in report)

**If --marketing:**

5. **Marketing Output** → `product/research/segments/YYYY-MM-DD_[segment]_marketing.md`

## Output Document Templates

### Hypothesis Card Template

```markdown
## Hypothesis H-[N]: [Job Name]

### Statement
"[Segment] wants [expected result] because [higher-level job],
but current solutions fail at [gap], which causes [negative emotion]."

### Supporting Evidence

| Type | Content | Source | Weight |
|------|---------|--------|--------|
| Quote | "[quote]" | [URL] | [High/Med/Low] |
| Pattern | [description] | [N sources] | [High/Med/Low] |

### Metrics
- **Importance**: [X]/10 (range: [Y-Z])
- **Satisfaction**: [X]/10 (range: [Y-Z])
- **Frequency**: [description]
- **GAP**: [10-Sat]

### Dual Scoring
- **AJTBD Priority**: (Imp × Freq × Gap) / 5 = [X]
- **ODI Opportunity**: [Y] (`ajtbd-methodology` -> Algorithm 2)

| Score Type | Value | Classification |
|------------|-------|----------------|
| AJTBD Priority | [X] | [CRITICAL/HIGH/MEDIUM/LOW — thresholds in `ajtbd-methodology` → Algorithm 1] |
| ODI Opportunity | [Y] | [Extreme/High/Moderate/Low — classes in `ajtbd-methodology` → Algorithm 2] |

### Evidence Level: [Strong | Moderate | Mixed | Weak | Minimal]
- Direct quotes: [N] from [N] independent sources
- Persona consistency: [N of N] personas
- Gaps: [missing job elements or forces]

### Four Forces
| Force | Level | Evidence |
|-------|-------|----------|
| Push | [H/M/L] | "[summary]" |
| Pull | [H/M/L] | "[summary]" |
| Anxiety | [H/M/L] | "[summary]" |
| Habit | [H/M/L] | "[summary]" |

### Risk Assessment
- What could be wrong: [list]
- Disconfirming evidence: [if found]
- Bias warnings: [if any]

### Validation Recommendation
- Method: [interview/survey/A-B test]
- Sample: [N users]
- Key questions: [list]
- Success criteria: [definition]
```

### Marketing Segment Template

```markdown
## Segment: "[Name]"

### Profile
- **Size (estimate)**: [if known]
- **Demographics**: [patterns]
- **Behavior**: [characteristics]

### Primary Job
[Job statement]

### Key Pain Point
> "[Direct quote]"

### Messaging Angles

| Angle | Example Copy | Confidence |
|-------|--------------|------------|
| Pain-focused | "[example]" | [high/medium/low] |
| Gain-focused | "[example]" | [high/medium/low] |
| Social proof | "[example]" | [high/medium/low] |

### Recommended Channels
1. [Channel 1] — [why]
2. [Channel 2] — [why]

### Test Suggestions
- [Test 1]: [description]
- [Test 2]: [description]
```

### Validation Plan Template

```markdown
## Validation Plan

### Critical Hypotheses

| Rank | Hypothesis | Method | Sample | Timeline | Success Criteria |
|------|------------|--------|--------|----------|------------------|
| 1 | H-X | [type] | [N] | [period] | [criteria] |

### Interview Script (for H-1)

**Opening:**
> "[Script]"

**Key Questions:**
1. "[Question]" — validates [element]
2. "[Question]" — validates [element]

**Probes:**
- If they say [X]: ask [Y]
- If they don't mention [Z]: probe directly

### Survey Questions (for H-2)

1. [Question] — [Scale/Options]
2. [Question] — [Scale/Options]

### A/B Test Setup (for H-3)

- **Variant A**: [description]
- **Variant B**: [description]
- **Metric**: [what to measure]
- **Significance**: [threshold]

### Feedback Integration

After receiving data:
1. `/hypothesis validate H-NNN [results]` — evidence-based binary verdict
2. `/learn` to save accuracy
3. Iterate hypotheses
```

## Integration with AJTBD Ecosystem

### Workflow After /research-segment

```
/research-segment → hypotheses
         │
         ├── /pizdej → stress-test hypothesis
         │
         ├── real interviews → validate (script: `ajtbd-methodology`)
         │
         ├── --marketing: A/B campaign → /hypothesis validate H-NNN
         │
         └── /learn → capture validation results
```

`/interview` and `/job-graph` are archived — restore per `archive/README.md`.

### Handoff to Other Agents

| If passing to... | Include |
|------------------|---------|
| `evaluator` | Risks and disconfirming evidence |

## Quality Gates

Before finalizing report:

| Criterion | Threshold | Check |
|-----------|-----------|-------|
| Source coverage | 5+ sources | Count unique URLs |
| Persona diversity | 2+ archetypes | Different Four Forces profiles |
| Evidence tagging | 100% answers | All marked [R/P/E/S] |
| Evidence levels | Documented | Cited per hypothesis |
| Validation plan | Specific | Concrete methods/questions |
| Bias audit | Completed | Checklist passed |
