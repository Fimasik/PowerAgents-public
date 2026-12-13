---
name: ajtbd-methodology
description: Use when the task IS an AJTBD interview, job analysis or a job graph ("скрипт интервью", "разбери интервью по джобам", "build a job graph"). Interview scripts, the segments-to-priorities workflow, job graph templates. NOT for research synthesis or segment selection (use research-methodology).
---

# AJTBD Methodology

Advanced Jobs-to-be-Done (AJTBD) framework for systematic user research that reveals the true structure of user needs through hierarchical job graphs.

## AJTBD vs Classic JTBD

| Aspect | Classic JTBD | AJTBD |
|--------|-------------|-------|
| Focus | Single job statement | Job graph with hierarchy |
| Structure | "When X, I want Y, so that Z" | Higher → Current → Lower level jobs |
| Depth | Surface-level needs | Multi-level job decomposition |
| Output | List of jobs | Visual job graph with relationships |
| Prioritization | Importance only | Importance × Frequency × Satisfaction Gap |

## Job Types

### Frequency-Based Jobs
Result achieved **every time** the job is performed.

**Examples:**
- Order groceries → receive groceries
- Take taxi to work → arrive at work
- Buy clothes → have new clothes
- Learn English words → know more vocabulary

**Interview focus:** Ask about typical/usual behavior patterns.

### Sequential Jobs
Jobs performed as **one-time projects** with clear start and end.

**Examples:**
- Buy an apartment → own an apartment
- Choose a car → have a car
- Relocate to another country → live in new country
- Get developer certification → be certified

**Interview focus:** Ask about the specific experience (past tense).

## Job Graph Structure

```
        ┌─────────────────────────────┐
        │    HIGHER-LEVEL JOB         │ ← Why? (emotional outcome)
        │ "Feel secure about future"  │
        └──────────────┬──────────────┘
                       │
        ┌──────────────▼──────────────┐
        │    MAIN JOB (Focus Area)    │ ← What result do you want?
        │   "Track spending patterns" │
        └──────────────┬──────────────┘
                       │
        ┌──────────────▼──────────────┐
        │    LOWER-LEVEL JOBS         │ ← How do you do it?
        │ • Categorize transactions   │
        │ • Set budget alerts         │
        │ • Compare monthly trends    │
        └─────────────────────────────┘
```

### Navigation Directions

| Direction | Question | Reveals |
|-----------|----------|---------|
| **Up** (Why?) | "What outcome do you want after getting {result}?" | Higher-level job, emotional drivers |
| **Down** (How?) | "What do you do to get {result}?" | Lower-level jobs, process steps |
| **Sideways** (Previous/Following) | "How did you get {result} before?" / "What after?" | Alternative solutions, job sequences |

## Core Job Elements

Each job in the graph must capture:

| Element | Question | Purpose |
|---------|----------|---------|
| **Expected Result** | "What result do you want?" | The job itself |
| **Solution** | "What do you use to get this result?" | Current approach |
| **Context** | "What situation triggers this?" | When/where it happens |
| **Trigger** | "At what point do you start?" | What initiates action |
| **Higher-Level Job** | "Why do you want this? To do what?" | Emotional/functional outcome |
| **Positive Emotions** | "How do you want to feel after?" | Desired emotional state |
| **Negative Emotions** | "What do you feel before getting result?" | Pain points |
| **Importance** | "1-10 where 10 = life/death?" | Priority indicator |
| **Frequency** | "How often do you do this?" | Occurrence rate |
| **Satisfaction** | "1-10 with current solution?" | Gap indicator |

## Four Forces Integration

Every job switch involves four behavioral forces:

```
         PUSH                              PULL
    (Pain with current)             (Attraction to new)
         ────────────► SWITCH ◄────────────
         ◄────────────        ────────────►
         HABIT                           ANXIETY
    (Inertia keeping old)          (Fears about new)
```

| Force | Questions to Ask | High Score Means |
|-------|------------------|------------------|
| **Push** | "What problems with current solution?" | Urgent need for change |
| **Pull** | "What attracts you to alternatives?" | Clear value proposition |
| **Anxiety** | "What concerns about switching?" | Need for reassurance |
| **Habit** | "What keeps you using current?" | Need for migration support |

**Strong opportunity:** High Push + High Pull, with addressable Anxiety and Habit.

## Interview Timing (60 min total)

| Phase | Duration | Purpose |
|-------|----------|---------|
| Introduction | 3 min | Set rules, warn about emotions |
| Qualifying | 10 min | Respondent background |
| Navigation to Jobs | 5 min | Identify main jobs/solutions |
| Deep Job Examination | 30 min | Full job card for 1-2 jobs |
| Previous/Following Jobs | 12 min | Explore job graph |
| Lower-Level Jobs | Optional | Drill down if needed |

## Quality Criteria for Jobs

A well-captured job must have:

- [ ] Clear expected result (not vague)
- [ ] Specific context/situation
- [ ] Identifiable trigger
- [ ] Connection to higher-level outcome
- [ ] Emotional dimension (positive and/or negative)
- [ ] Quantified importance (1-10)
- [ ] Quantified satisfaction (1-10)
- [ ] At least one problem or pain point

**Red flags:**
- Job sounds like a feature ("I want a button that...")
- No emotional component
- Can't identify when it happens
- Importance below 5 (likely not a real job)

## Prioritization Matrix

Two complementary algorithms for job prioritization:

### Algorithm 1: AJTBD Priority (Frequency-Weighted)

```
AJTBD Priority = (Importance × Frequency × Gap) / 5

Where:
- Importance: 1-10 scale
- Frequency: 1 (yearly) to 10 (daily)
- Gap: 10 - Satisfaction (dissatisfaction score)
```

**AJTBD Priority thresholds** — the single definition; every other file points here:

| Priority Score | Category | Action |
|----------------|----------|--------|
| > 50 | CRITICAL | Focus here — high importance, frequent, poorly served |
| 30-50 | HIGH | Include in roadmap |
| 15-30 | MEDIUM | Backlog — monitor, may become HIGH |
| < 15 | LOW | Ignore for now — well-served or infrequent |

**Best for**: Consumer products where frequency matters (apps, services, tools)

### Algorithm 2: ODI Opportunity Score (Strategyn)

```
ODI Opportunity = Importance + max(0, Importance - Satisfaction)
```

| Opportunity Score | Classification | Action |
|-------------------|----------------|--------|
| > 15 | EXTREME | Must pursue immediately |
| 12-15 | HIGH | Priority opportunity |
| 10-12 | MODERATE | Consider for roadmap |
| < 10 | LOW | Skip for now |

**Best for**: B2B products, enterprise, high-stakes decisions where frequency is less relevant

### When to Use Which Algorithm

| Context | Algorithm | Why |
|---------|-----------|-----|
| Consumer app, daily use | AJTBD | Frequency amplifies opportunity |
| Enterprise B2B | ODI | Frequency less relevant than importance |
| Mixed/unclear | Calculate both | Compare rankings, investigate divergence |
| High-stakes decisions | ODI | Mathematical rigor, proven 86% success rate |

### Combined Analysis Template

```markdown
| Job | Imp | Freq | Sat | Gap | AJTBD | ODI | Action |
|-----|-----|------|-----|-----|-------|-----|--------|
| [job] | [1-10] | [1-10] | [1-10] | [10-Sat] | [(I×F×G)/5] | [I+max(0,I-S)] | [priority] |
```

**Divergence check**: If AJTBD and ODI give different rankings, investigate:
- High frequency + low importance = AJTBD overweights → use ODI
- Low frequency + high importance = AJTBD underweights → use ODI
- Both agree = high confidence in priority

## Common Mistakes

| Mistake | How to Avoid |
|---------|--------------|
| Accepting features as jobs | Ask "what result?" not "what feature?" |
| Stopping at surface level | Always ask "why?" at least twice |
| Missing emotional drivers | Explicitly ask about feelings |
| Skipping satisfaction score | Critical for prioritization |
| Confusing solutions with jobs | Jobs are outcomes, solutions are tools |
| Leading the respondent | Ask open questions, don't suggest answers |
| Averaging importance | If 8+, ask "why so high?" to confirm |

## Integration with Product Development

```
Job Graph Analysis → High-Priority Jobs → Feature Ideation → Task Creation
                                                                  ↓
                                              Uses prd-template with Four Forces
```

**From job to task:**
1. Identify highest-priority job (by score)
2. Analyze Four Forces for that job
3. Generate solution hypotheses
4. Create task using `prd-template` skill
5. Populate Behavioral Forces from interview data

## When to Use AJTBD

| Use AJTBD | Don't Use AJTBD |
|-----------|-----------------|
| New product development | Quick bug fixes |
| Major feature decisions | Minor UI tweaks |
| Market entry strategy | Technical refactoring |
| Pivot evaluation | Performance optimization |
| User segment analysis | Internal tools |
| Competitor differentiation | Compliance features |

## Related Skills

- `references/interview-guide.md` — Interview scripts and question templates
- `references/job-graph-template.md` — Job graph visualization templates
- `cognitive-bias-detector` — Audit interview analysis for biases
- `prd-template` — Convert jobs to development tasks


## Reference Files (progressive disclosure)

MANDATORY ROUTING: before executing a task in this domain, use the Read tool on the matching references/ file below — the hub overview alone is NOT sufficient for execution. Do not preload files the task does not need.

| File | When to read |
|------|--------------|
| `references/interview-guide.md` | Interview scripts and question templates |
| `references/workflow.md` | Full research workflow: segments → hypotheses → interviews → scoring |
| `references/job-graph-template.md` | Job graph and prioritization matrix templates |
