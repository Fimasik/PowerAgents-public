# Job Graph Template

Templates for synthesizing AJTBD interview data into actionable job graphs.

## Job Graph Document Structure

```markdown
# Job Graph: [Product/Segment]

**Generated**: YYYY-MM-DD
**Based on**: [N] interviews
**Segment**: [Target user segment]
**Product Area**: [Feature/product being researched]

## Executive Summary

[2-3 sentences summarizing the key jobs and top priorities]

## Visual Job Graph

[Mermaid diagram]

## Structured Job List

[Hierarchical text representation]

## Priority Matrix

[Scoring and recommendations]

## Opportunity Analysis

[Where to focus]

## Data Quality Notes

[Gaps and limitations]
```

---

## Visual Format: Mermaid Diagram

### Basic Job Hierarchy

```mermaid
graph TD
    subgraph "Higher-Level Jobs"
        H1[Feel financially secure]
        H2[Have peace of mind]
    end

    subgraph "Main Jobs"
        M1[Track spending patterns]
        M2[Stay within budget]
    end

    subgraph "Lower-Level Jobs"
        L1[Categorize transactions]
        L2[Set spending alerts]
        L3[Review monthly reports]
    end

    H1 --> M1
    H1 --> M2
    M1 --> L1
    M1 --> L3
    M2 --> L2
```

### Job Graph with Priorities

```mermaid
graph TD
    classDef critical fill:#ff6b6b,stroke:#c92a2a,color:#fff
    classDef high fill:#ffd43b,stroke:#fab005,color:#000
    classDef medium fill:#69db7c,stroke:#37b24d,color:#000
    classDef low fill:#e9ecef,stroke:#adb5bd,color:#000

    H1[Higher Job: Feel secure about finances]
    M1[Main Job: Track spending<br/>Priority: 72]:::critical
    M2[Main Job: Plan for goals<br/>Priority: 45]:::high
    L1[Lower: Categorize<br/>Priority: 28]:::medium
    L2[Lower: Set alerts<br/>Priority: 15]:::low

    H1 --> M1
    H1 --> M2
    M1 --> L1
    M1 --> L2
```

### Job Sequence (Previous → Current → Following)

```mermaid
graph LR
    subgraph "Previous Solutions"
        P1[Spreadsheet tracking]
        P2[Bank app]
    end

    subgraph "Current Focus"
        C1[Budgeting app]
    end

    subgraph "Following Jobs"
        F1[Investment planning]
        F2[Tax preparation]
    end

    P1 -.-> C1
    P2 -.-> C1
    C1 --> F1
    C1 --> F2
```

---

## Structured Text Format

### Full Job Card

```markdown
## Job: [Expected Result]

**Level**: [Higher / Main / Lower]
**Type**: [Frequency-based / Sequential]
**ID**: J-[number]

### Core Elements

| Element | Value |
|---------|-------|
| **Expected Result** | [What user wants to achieve] |
| **Solution** | [What they currently use] |
| **Context** | [When/where this happens] |
| **Trigger** | [What initiates action] |
| **Higher-Level Job** | [Why they want this → links to J-X] |

### Emotional Drivers

| Type | Description |
|------|-------------|
| **Positive (desired)** | [How they want to feel after] |
| **Negative (avoided)** | [What they feel before/without] |

### Metrics

| Metric | Score | Notes |
|--------|-------|-------|
| **Importance** | [X]/10 | [Why high/low] |
| **Frequency** | [X per week/month] | |
| **Satisfaction** | [X]/10 | |
| **GAP** | [10 - Satisfaction] | |

### Priority Score

```
Priority = (Importance × Frequency × GAP) / 5
         = ([X] × [Y] × [Z]) / 5
         = [SCORE]
```

### Four Forces Analysis

| Force | Level | Evidence |
|-------|-------|----------|
| **Push** | [H/M/L] | [Quote or observation] |
| **Pull** | [H/M/L] | [Quote or observation] |
| **Anxiety** | [H/M/L] | [Quote or observation] |
| **Habit** | [H/M/L] | [Quote or observation] |

### Problems Identified

1. [Problem 1]
2. [Problem 2]

### Related Jobs

- **Parent**: J-[X] ([Higher job name])
- **Children**: J-[Y], J-[Z]
- **Previous**: J-[A] (what they did before)
- **Following**: J-[B] (what they do after)

### Supporting Quotes

> "[Direct quote from interview]"
> — Participant [ID]

### Data Source

- Interview [ID], Date [YYYY-MM-DD]
- Confidence: [High/Medium/Low]
```

---

## Priority Matrix Template

### Calculation

```
Priority Score = (Importance × Frequency_Score × GAP) / 5

Where:
- Importance: 1-10 (from interview)
- Frequency_Score: Convert frequency to 1-10
  - Daily = 10
  - Multiple times per week = 8
  - Weekly = 6
  - Multiple times per month = 4
  - Monthly = 3
  - Quarterly = 2
  - Yearly = 1
- GAP = 10 - Satisfaction_Score
```

### Priority Matrix Table

```markdown
## Priority Matrix

| Job ID | Job Name | Imp. | Freq. | Sat. | GAP | Priority | Action |
|--------|----------|------|-------|------|-----|----------|--------|
| J-01 | Track spending | 9 | 8 | 5 | 5 | **72** | CRITICAL |
| J-02 | Set budget | 8 | 6 | 4 | 6 | 57.6 | CRITICAL |
| J-03 | Categorize | 7 | 8 | 7 | 3 | 33.6 | HIGH |
| J-04 | View reports | 6 | 4 | 8 | 2 | 9.6 | LOW |
```

Action = the category from the AJTBD Priority thresholds in the hub (`SKILL.md` → Prioritization Matrix → Algorithm 1).

---

## Opportunity Analysis Template

```markdown
## Opportunity Analysis

### Top 3 Priority Jobs

#### 1. [Job Name] (Priority: [X])

**Why this matters:**
[2-3 sentences explaining the opportunity]

**Current pain:**
- [Pain point 1]
- [Pain point 2]

**Desired outcome:**
[What success looks like]

**Solution directions:**
- [ ] [Potential solution 1]
- [ ] [Potential solution 2]

**Four Forces assessment:**
- Push: [Strong/Moderate/Weak]
- Pull: [Strong/Moderate/Weak]
- Risks: [Anxiety and Habit concerns to address]

---

#### 2. [Job Name] (Priority: [X])
[Same structure]

---

#### 3. [Job Name] (Priority: [X])
[Same structure]

---

### Jobs to Ignore (for now)

| Job | Reason to Deprioritize |
|-----|------------------------|
| [Job X] | Low importance (< 5) |
| [Job Y] | Already satisfied (> 8) |
| [Job Z] | Too infrequent to matter |

### Jobs Needing More Research

| Job | What's Missing | Next Step |
|-----|----------------|-----------|
| [Job A] | Only 1 data point | Interview 2 more users |
| [Job B] | Unclear emotional driver | Deep dive interview |
```

---

## Data Quality Assessment

```markdown
## Data Quality Notes

### Interview Coverage

| Metric | Value | Target | Status |
|--------|-------|--------|--------|
| Total interviews | [N] | 5-8 | [OK/Need more] |
| Unique segments | [N] | 2-3 | [OK/Need more] |
| Avg. job depth | [N] elements | 7+ | [OK/Shallow] |

### Confidence by Job

| Job ID | Data Points | Confidence | Notes |
|--------|-------------|------------|-------|
| J-01 | 5 | HIGH | Consistent across interviews |
| J-02 | 2 | MEDIUM | Need validation |
| J-03 | 1 | LOW | Single source |

### Known Gaps

- [ ] [What data is missing]
- [ ] [Segments not covered]
- [ ] [Questions not asked]

### Potential Biases

- [ ] Selection bias: [Description if present]
- [ ] Survivorship bias: [Description if present]
- [ ] Confirmation bias: [Description if present]

### Recommended Follow-up

1. [Action 1]
2. [Action 2]
```

---

## Storage Location

```
product/research/job-graphs/
└── YYYY-MM-DD_[segment-name].md
```

**Example:** `product/research/job-graphs/2024-12-30_gift-givers.md`

---

## Synthesis Checklist

Before finalizing a job graph:

- [ ] All jobs have complete elements (result, context, trigger, etc.)
- [ ] Higher-level connections established
- [ ] Priority scores calculated
- [ ] Four Forces analyzed for top jobs
- [ ] Mermaid diagram renders correctly
- [ ] Supporting quotes included
- [ ] Data quality assessed
- [ ] Opportunities clearly identified
- [ ] Bias check performed
- [ ] Recommendations actionable

---

## Integration with Task Creation

After job graph is complete:

```
1. Identify top-priority job from matrix
2. Use /create-prd [job name]
3. prd-template will auto-populate:
   - Trigger & Problem → from job context + problems
   - Behavioral Forces → from Four Forces analysis
   - User Story → from job elements
```
