# Segment Selection Methodology (B2C & B2B)

This skill contains the Advanced JTBD framework for B2C and B2B segment analysis and selection.

---

## Core Principle: What is a Segment?

> A segment is **NOT** a demographic group, single job, or customer role.
> A segment is **people with a similar bundle of jobs performed in a similar context with similar success criteria**.

### Segment Definition Components

| Component | What It Is | Example |
|-----------|------------|---------|
| **Core Jobs** | 1-4 jobs the product fully executes | "Find age-appropriate gift quickly" |
| **Big Job** | Higher-level motivation | "Be a good parent" |
| **Context** | Situation, role, trigger | "Busy parent during holiday season" |
| **Criteria** | How success is judged | "Fast, not expensive, memorable" |

---

## Input Requirements

Before starting, you need:

```
1. **Product Context**:
   - Product name and description
   - Product category
   - Key features
   - Any existing positioning

2. **Analysis Parameters**:
   - Region: US | EU | global (default: US)
   - Depth: quick | standard | deep (default: standard)
   - Include marketing output: yes/no

3. **Context Signals** (if available):
   - Target audience hints from materials
   - Competitor mentions
   - Pricing model
```

If product context is missing, return and name what is missing rather than inferring a product.

---

## Workflow: 5 Phases

| Phase | What happens | Visible to user |
|-------|--------------|-----------------|
| 1. Web Research | Market data and user signals (below) | no |
| 2. Segment Generation | Generate 7-10 hypothetical segments | no — DO NOT output the full list |
| 3. Parameter Analysis | Score each by the 4 parameters | no — DO NOT output full scoring |
| 4. Ranking & Selection | Sort, take top 5, verify context diversity | no |
| 5. Output Generation | Top 5 only, sorted by attractiveness | yes — the ONLY visible phase |

Before producing output, Read `.claude/skills/doc-templates/references/segment-analysis.md` for the exact B2C/B2B format, marketing-output section and worked examples.

### Web Research

> Execute only if depth=standard|deep. Skip for depth=quick.

**Search queries:**
```
[product category] market size [current year]
[product category] target audience demographics
[product category] user pain points reddit
[product category] competitor analysis
[segment type] buying behavior trends
```

**For each source, document:**

```yaml
source:
  url: [URL]
  type: [market-report | user-discussion | competitor | trend]
  relevance: [HIGH | MEDIUM | LOW]
  key_findings:
    - [finding 1]
    - [finding 2]
```

**Depth requirements:**
- quick: 0 sources (use domain knowledge)
- standard: 3-5 sources
- deep: 7-10 sources

---

## AJTBD Job Hierarchy

Understanding job levels is critical for proper segmentation.

### Job Levels

```
BIG JOB (Why?)
  │  Higher-level motivation, life goal
  │  Product CANNOT fully execute this
  │  Example: "Be financially secure"
  ▼
CORE JOB (What user pays for)
  │  Highest-level job product FULLY executes
  │  This is where purchase decision happens
  │  Example: "Track all my spending automatically"
  ▼
SMALL JOBS (Supporting)
  │  Lower-level jobs, product may/may not execute
  │  Example: "Categorize transactions"
  ▼
MICRO JOBS (UX-level)
     Task-level, not for segmentation
     Example: "Enter credentials"
```

### Finding the Right Level

| If job level is... | Problem | Solution |
|--------------------|---------|----------|
| Too low (Micro/Small) | Segment too narrow, irrelevant | Move up: "What result does completing this task achieve?" |
| Too high (Life goal) | Too abstract, can't make product decisions | Move down: "What specific result must happen for this?" |
| Just right (Core) | Product can fully deliver this result | This is your segmentation anchor |

---

## Job Definition Template

Full job structure for segment analysis:

```yaml
When:
  context: "[Situation in which job is performed]"
  past_experience: "[Why this specific job matters to them]"
  person_specifics: "[Role, characteristics affecting job choice]"
  negative_emotions: "[What they feel before job is done]"
  trigger: "[Event that initiates job execution]"

Want: "[Expected result]"
  success_criteria:
    - "[Criterion 1: fast, cheap, easy, reliable, etc.]"
    - "[Criterion 2]"

So that:
  higher_job: "[Result of higher-level job]"
  emotional_outcome: "[How they want to feel after]"
```

### Simplified Format for Output

```markdown
**When** [context/trigger], **want** [expected result]
- Criteria: [fast, cheap, reliable, prestigious, etc.]
```

---

## B2C Segment Structure Template

Each B2C segment must contain:

```yaml
segment_name: "[Descriptive, memorable name]"

# 1-4 Core Jobs (what they pay for)
core_jobs:
  - when: "[context + trigger]"
    want: "[expected result]"
    criteria: "[how they judge success]"

# 1 Big Job (why they do Core Jobs)
big_job:
  want: "[higher-level outcome]"
  so_that: "[life goal / emotional state]"

# Who they are (context, not demographics)
who_they_are:
  role: "[Their role/persona type]"
  life_situation: "[Context creating these jobs]"
  trigger: "[What initiates job execution]"

# Success criteria for all jobs
criteria:
  - "[Criterion 1]"
  - "[Criterion 2]"

context_differentiators:
  - "[what makes this segment distinct from others]"
```

### Segment Quality Checklist (both modes)

- [ ] 1-4 specific Core Jobs (not vague)
- [ ] 1 clear Big Job with emotional component
- [ ] Distinct context from other segments
- [ ] Clear success criteria
- [ ] Identifiable trigger for job execution
- [ ] Realistic and addressable with product

---

## B2B Segment Framework

B2B segmentation adds complexity due to organizational buying dynamics.

### B2B vs B2C Key Differences

| Factor | B2C | B2B |
|--------|-----|-----|
| **Buyer** | Individual | Company (via DM) |
| **Core Jobs** | Personal jobs | Business + DM personal jobs |
| **Big Job** | Life goal | Often DM's career goal |
| **Decision** | Individual | Multiple stakeholders |
| **Criteria** | Personal success | Company + DM success |

Stakeholders have multiple roles (buyer, user, influencer, blocker); decision chains can include complex approval processes and B2B2C paths.

### B2B Segment Structure Template

```yaml
segment_name: "[Descriptive name]"

# Core Jobs can be business AND/OR personal
business_core_jobs: # Company-level jobs
  - when: "[company context/trigger]"
    want: "[expected business result]"
    criteria: "[how company judges success]"

dm_personal_core_jobs: # Decision Maker's personal jobs
  - when: "[DM situation/trigger]"
    want: "[expected personal result]"
    criteria: "[how DM judges personal success]"

big_job: # Often DM's personal career/life motivation
  want: "[higher-level outcome - often career goal]"
  so_that: "[personal/professional life goal]"
  # Examples: "get promoted", "avoid blame", "save my team", "be recognized"

who_they_are:
  company_type: "[size, industry, stage, situation]"
  dm_role: "[title, seniority, responsibilities]"
  organizational_context: "[growth, crisis, transformation, etc.]"
  trigger: "[what initiates the search for solution]"
  other_stakeholders: "[who else is involved in decision]"

criteria:
  company_criteria:
    - "[ROI, efficiency, compliance, etc.]"
  dm_criteria:
    - "[looks good, avoids blame, saves time, etc.]"

decision_dynamics:
  decision_maker: "[who actually decides]"
  influencers: "[who affects the decision]"
  budget_holder: "[who pays]"
  users: "[who will use the product]"
```

### DM Personal Jobs Framework

In B2B, Decision Makers have personal motivations that often drive purchases:

| DM Personal Job Type | Examples |
|----------------------|----------|
| **Career advancement** | Get promoted, get recognized, build reputation |
| **Risk avoidance** | Don't be blamed, avoid mistakes, cover bases |
| **Time/effort savings** | Work less overtime, reduce stress, simplify work |
| **Political gains** | Look innovative, beat internal rivals, please boss |
| **Self-preservation** | Keep job, protect team, maintain budget |

**Key insight**: B2B purchases often succeed or fail based on how well they serve DM's personal jobs, not just business jobs.

### B2B Quality Checklist

- [ ] DM role clearly identified
- [ ] Both business AND DM personal jobs considered
- [ ] Decision dynamics mapped (DM, influencers, users, blockers)
- [ ] Dual criteria defined (company + DM)
- [ ] Trigger identified at company AND DM level
- [ ] Big Job reflects DM's personal motivation

---

## Four-Parameter Analysis Framework

Analyze each segment by 4 dimensions:

### 1. TAM / SAM / SOM (Market Sizing)

| Metric | Definition | Calculation Pattern |
|--------|------------|---------------------|
| **TAM** | Total Addressable Market | [# people with job] × [frequency/year] × [avg spend] |
| **SAM** | Serviceable Available Market | TAM × [% reachable with model] × [% in geography] |
| **SOM** | Serviceable Obtainable Market | SAM × [realistic capture rate] |

**B2C Calculation Example:**

```
TAM for "busy parents buying gifts":
- US parents: 65M
- Who buy gifts for kids: 80% = 52M
- Avg gifts/year: 8
- Avg spend/gift: $50
- TAM = 52M × 8 × $50 = $20.8B

SAM (mobile app, English-speaking):
- 70% smartphone users = 36.4M
- SAM = 36.4M × 8 × $50 = $14.6B

SOM (Year 1, organic + paid):
- Realistic capture: 0.1% = 36,400 users
- SOM = 36,400 × 8 × $50 = $14.6M
```

**B2B Calculation Example:**

```
TAM for "HR automation for mid-market":
- US companies 100-1000 employees: 200K
- With HR pain points: 70% = 140K
- Avg deal size: $25K/year
- TAM = 140K × $25K = $3.5B

SAM (SaaS model, direct sales):
- Tech-savvy industries: 40% = 56K companies
- SAM = 56K × $25K = $1.4B

SOM (Year 1-2, with 5 sales reps):
- Realistic close rate: 0.5% = 280 companies
- SOM = 280 × $25K = $7M
```

**Always show calculation logic, not just final numbers.**

### 2. Value for Customer

Score: Low (1) / Medium (2) / High (3)

| Criterion | Low | Medium | High |
|-----------|-----|--------|------|
| **Job bundle closure** | Addresses 1 job partially | Addresses 1-2 jobs well | Addresses full job bundle |
| **vs Alternatives** | Similar to existing | Better in some criteria | Significantly better |
| **Critical Path gaps** | Doesn't fix gaps | Fixes some gaps | Eliminates key gaps |
| **End-to-end** | Needs many complements | Needs 1-2 complements | Works standalone |

### 3. Profitability

Score: Low (1) / Medium (2) / High (3)

| Factor | Low | Medium | High |
|--------|-----|--------|------|
| **Frequency** | Yearly | Monthly | Weekly+ |
| **Ticket size** | <$10 | $10-100 | >$100 |
| **LTV potential** | One-time | 2-5 purchases | Recurring/subscription |
| **Upsell potential** | None | 1-2 related jobs | Multiple jobs to monetize |
| **Willingness to pay** | Price-sensitive | Will pay for value | Happy to pay for solution |

Also weigh role economics: individual paying vs company paying.

### 4. Scalability

Score: Low (1) / Medium (2) / High (3)

| Factor | Low | Medium | High |
|--------|-----|--------|------|
| **Channel access** | Hard to reach | 1-2 clear channels | Multiple direct channels |
| **Payment habits** | Never pay for this | Sometimes pay | Regularly pay |
| **Segment size** | Niche (<100K) | Medium (100K-10M) | Large (>10M) |
| **Growth rate** | Declining | Stable | Growing 10%+/year |
| **Competition** | Very crowded | Some players | Underserved |

---

## Scoring & Ranking

### Scoring Matrix

For each segment:

```yaml
segment: "[name]"
scores:
  tam_sam_som:
    tam: "$[X]B"
    sam: "$[X]M"
    som: "$[X]M"
    ratio_score: [1-3] # based on SOM attractiveness
  value: [1-3]
  profitability: [1-3]
  scalability: [1-3]
total_weighted: [calculated]
```

### Method 1: Weighted Attractiveness Formula

```
Attractiveness = (Value × 0.30) + (Profitability × 0.25) + (Scalability × 0.25) + (TAM_SOM_Ratio × 0.20)

Where TAM_SOM_Ratio score:
- SOM < $1M → 1
- SOM $1-10M → 2
- SOM > $10M → 3
```

### Method 2: ODI Opportunity Score (for Job Prioritization)

When prioritizing which jobs within a segment to address, score each job with ODI Opportunity (formula and classes: `ajtbd-methodology` -> Algorithm 2).

| Class | Focus |
|-------|-------|
| EXTREME | Must-have feature |
| HIGH | Core differentiator |
| MODERATE | Nice-to-have |
| LOW | Deprioritize |

**Use ODI when**: Deciding which jobs in a segment to focus product on
**Use Attractiveness when**: Deciding which segments to target

### Combined Analysis

```markdown
## Segment Prioritization

| Segment | Attractiveness | Top Job Opp Score | Combined Action |
|---------|----------------|-------------------|-----------------|
| [name] | [1-3] | [calc] | [priority] |

### Decision Matrix
- High Attractiveness + High Opp → PRIMARY SEGMENT
- High Attractiveness + Low Opp → MONITOR (saturated?)
- Low Attractiveness + High Opp → NICHE OPPORTUNITY
- Low Attractiveness + Low Opp → SKIP
```

### Ranking Process

1. Score all 7-10 segments on Attractiveness
2. For top segments, calculate ODI Opportunity for key jobs
3. Sort by combined ranking
4. Verify top 5 have context diversity
5. Prepare detailed output for top 5 only

---

## Output Format Templates

### B2C Segment Card

```markdown
---

## Segment [N]: [Segment Name]

### Core Jobs

- **When** [context/trigger], **want** [expected result]
- **When** [context/trigger], **want** [expected result]

### Success Criteria

- [Criterion 1]
- [Criterion 2]

### Who They Are

- **Role**: [customer role]
- **Life Situation**: [context]
- **Trigger**: [what initiates]

### Big Job

**Want** [higher-level outcome], **so that** [emotional/life goal]

### TAM / SAM / SOM

- **TAM**: $[X]B — [calculation: X people × Y frequency × $Z spend]
- **SAM**: $[X]M — [calculation: TAM × reachable % × geography %]
- **SOM**: $[X]M — [calculation: SAM × capture rate]

### Why This Segment is Attractive

[1-2 substantive paragraphs covering]:
- Value fit (job bundle closure, vs alternatives)
- Profitability (frequency, LTV, upsells)
- Scalability (channels, payment habits, size)
- Competition gaps
- Expansion potential

---
```

### B2C Marketing Extension (if requested)

```markdown
### Marketing Angles

| Angle | Message Hook | Channel |
|-------|--------------|---------|
| Pain-focused | [Frustration hook] | Facebook, Reddit |
| Aspiration | [Big Job hook] | Instagram, TikTok |
| Solution | [Core Job hook] | Google, YouTube |

### Positioning Statement

For [role] who [context/trigger], [Product] is the [category]
that [Core Job result], unlike [alternatives] which [limitation].

### A/B Test Recommendations

1. Pain vs Aspiration — emotional trigger test
2. Feature vs Outcome — specifics vs benefits
3. Channel test — [primary] vs [secondary]
```

---

### B2B Segment Card

```markdown
---

## Segment [N]: [Segment Name]

### Core Jobs (Business and/or Personal)

**Business Jobs:**
- **When** [company context/trigger], **want** [expected business result]
- ...

**DM Personal Jobs:**
- **When** [DM situation/trigger], **want** [personal expected result]
- ...

### Success Criteria

**Company perspective:**
- [ROI, efficiency, compliance, etc.]

**DM perspective:**
- [Looks good, avoids blame, saves time, etc.]

### Who They Are

- **Company Type**: [size, industry, stage, situation]
- **DM Role**: [title, seniority, responsibilities]
- **Organizational Context**: [growth, crisis, transformation, etc.]
- **Trigger**: [what initiates the search for solution]

### Big Job (Often DM's Personal Motivation)

**Want** [higher-level outcome], **so that** [life goal/career outcome]

> Example: "Want to successfully implement new system so that I get recognized
> for modernizing the department and position myself for promotion"

### TAM / SAM / SOM

- **TAM**: $[X]B — [calculation: companies × avg deal × frequency]
- **SAM**: $[X]M — [calculation: reachable with current model in region]
- **SOM**: $[X]M — [calculation: capturable in 1-2 years]

### Why This Segment is Attractive

[1-2 paragraphs analyzing]:
- Business value fit (how well product closes business jobs)
- DM personal value (how product helps DM achieve personal goals)
- Purchase dynamics (who influences, who decides, who pays)
- Profitability (deal size, expansion, retention)
- Scalability (channels, buying patterns, competition)

---
```

### B2B Marketing Extension (if requested)

```markdown
### Marketing Angles

**Business Value Messaging:**
| Angle | Message Hook | Channel |
|-------|--------------|---------|
| Efficiency | [ROI/time savings hook] | LinkedIn, Industry events |
| Risk reduction | [Compliance/security hook] | Email, Webinars |
| Competitive edge | [Innovation/speed hook] | Content marketing |

**DM Personal Value Messaging:**
| Angle | Message Hook | Channel |
|-------|--------------|---------|
| Career advancement | [Recognition/promotion hook] | LinkedIn InMail |
| Risk avoidance | [Don't be blamed hook] | Case studies |
| Time savings | [Work-life balance hook] | Retargeting |

### Positioning Statement

For [company type] where [DM role] needs to [business job],
[Product] is the [category] that [business result],
unlike [alternatives] which [limitation].

**Personal angle for DM:**
Help [DM role] [personal outcome] by [how product enables it].

### B2B Channel Strategy

| Channel | Why | Approach |
|---------|-----|----------|
| LinkedIn | [DM presence] | [Specific tactic] |
| Industry events | [Trust building] | [Specific tactic] |
| Partner ecosystem | [Warm intros] | [Specific tactic] |

### Estimated Deal Economics

| Metric | Estimate | Basis |
|--------|----------|-------|
| Avg Deal Size | $[X]K | [Calculation] |
| Sales Cycle | [X] weeks | [Industry typical] |
| CAC | $[X]K | [Channel costs] |
| LTV:CAC | [X]:1 | [Health indicator] |
```

---

## Critical Path Guidance

The Critical Path is the sequence of steps a person MUST complete to achieve their Big Job.

### Why It Matters for Segmentation

- If product doesn't cover a critical step → user "falls off"
- Gaps in Critical Path = opportunity for differentiation
- Understanding path helps identify true job bundle

### Critical Path Analysis

```
Big Job: "Successfully give a meaningful gift"

Critical Path:
1. Realize need for gift ← trigger
2. Know recipient's interests ← info gathering
3. Find suitable options ← discovery [often broken]
4. Compare and decide ← evaluation
5. Purchase ← transaction
6. Deliver/wrap ← logistics
7. See recipient's reaction ← outcome

Product intervention points:
- Step 3: Discovery - our core value
- Step 4: Comparison - decision support
- Step 5: Purchase - seamless checkout

Gap we close: Steps 3-4 (discovery → decision)
```

### Questions for Path Analysis

- What steps MUST happen before Core Job?
- Where do people "fall off" today?
- What's the biggest friction point?
- Which step does our product solve?

---

## Anti-Patterns: What to Avoid

| Don't | Why | Do Instead |
|-------|-----|------------|
| Use "pain" | Not AJTBD vocabulary | Motivations, situations, criteria |
| Segment by demographics alone | Demographics ≠ jobs | Demographics as filter, jobs as anchor |
| Include Micro Jobs | Too low-level for strategy | Focus on Core and Big Jobs |
| Output all 7-10 segments | Overwhelming, dilutes focus | Show only top 5 |
| Skip calculation logic | Estimates seem arbitrary | Always show math |
| Guess without research | Low quality | Do web research for standard/deep |
| Similar contexts | Low strategic value | Ensure distinct situations |
| Vague job descriptions | Can't act on them | Be specific and concrete |

---

## Quality Checklist

Before finalizing output:

- [ ] Exactly 5 segments (not 4, not 6)
- [ ] Each has 1-4 Core Jobs (not more)
- [ ] Each has exactly 1 Big Job
- [ ] Each has clear success criteria
- [ ] TAM/SAM/SOM with calculation logic shown
- [ ] "Why Attractive" is 1-2 substantive paragraphs
- [ ] No demographics-only segmentation
- [ ] No "pain" terminology
- [ ] Segments are contextually distinct
- [ ] Output is in English
- [ ] If marketing requested, all angles present

---

## Integration with Other Commands

| After /segment --b2c or --b2b | Use |
|------------------------------------|-----|
| `/research-segment [product] [segment]` | Generate hypotheses for top segment |
| Real interviews (`ajtbd-methodology` script; `/interview`, `/job-graph` are archived — `archive/README.md`) | Validate segment with real users/DMs |
| `/create-prd [based on segment job]` | Create development task |
| `/pizdej [segment analysis]` | Stress-test conclusions |

### B2C vs B2B Command Selection

| Use Case | Command |
|----------|---------|
| Consumer product, individual buyers | `/segment --b2c` |
| Business product, company buyers | `/segment --b2b` |
| Prosumer/SMB (blur between) | Start with `/segment --b2b`, consider both |
| Marketplace (two-sided) | Run both, analyze each side |
