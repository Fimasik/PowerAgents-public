#### B2C Output Format

```markdown
---

## Segment [N]: [Segment Name]

### Core Jobs

- **When** [context/trigger], **want** [expected result]
- **When** [context/trigger], **want** [expected result]
- ...

### Success Criteria

- [Criterion 1: e.g., "fast", "cheap", "without errors"]
- [Criterion 2]
- [Criterion 3]

### Who They Are

- **Role**: [customer role]
- **Life Situation**: [context creating jobs]
- **Trigger**: [what initiates job execution]

### Big Job

**Want** [higher-level outcome], **so that** [life goal/emotional outcome]

### TAM / SAM / SOM

- **TAM**: $[X]B — [brief calculation logic with numbers]
- **SAM**: $[X]M — [brief calculation logic with numbers]
- **SOM**: $[X]M — [brief calculation logic with numbers]

### Why This Segment is Attractive

[1-2 paragraphs explaining]:
- Why this segment offers high value (product fit, gap closure)
- Why profitability is promising (frequency, LTV, upsells)
- Why scalability is favorable (channels, payment habits)
- Competition gaps or unmet jobs creating opportunity
- Potential for expansion within segment

---
```

---

#### B2B Output Format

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

[1-2 paragraphs explaining]:
- Business value fit (how well product closes business jobs)
- DM personal value (how product helps DM achieve personal goals)
- Purchase dynamics (who influences, who decides, who pays)
- Profitability (deal size, expansion, retention)
- Scalability (channels, buying patterns, competition)

---
```

---

### Phase 6: Marketing Output (if requested)

---

#### B2C Marketing Output

```markdown
### Marketing Angles

| Angle | Message Hook | Channel |
|-------|--------------|---------|
| Pain-focused | [Hook addressing frustration] | Facebook, Reddit |
| Aspiration | [Hook addressing Big Job] | Instagram, TikTok |
| Solution | [Hook addressing Core Job] | Google Search, YouTube |

### Positioning Statement

For [segment role] who [context/trigger], [Product] is the [category]
that [Core Job result], unlike [alternatives] which [gap/limitation].

### A/B Test Recommendations

1. **Pain vs Aspiration** — Test emotional trigger resonance
2. **Feature vs Outcome** — Test specifics vs benefits focus
3. **Channel**: [primary] vs [secondary] — Test acquisition efficiency

### Estimated CAC Range

- Low: $[X] (organic, referrals)
- Mid: $[X] (content marketing, SEO)
- High: $[X] (paid acquisition at scale)
```

---

#### B2B Marketing Output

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


## Example Output Structure

### B2C Example

```markdown
# B2C Segment Analysis: [Product Name]

**Region**: [US/EU/global]
**Date**: YYYY-MM-DD
**Depth**: [quick/standard/deep]

## Executive Summary

[2-3 sentences on key finding: which segments are most promising and why]

---

## Segment 1: [Name]
[Full B2C segment card]

...

## Summary Matrix

| Rank | Segment | Primary Core Job | TAM | SOM | Key Advantage |
|------|---------|------------------|-----|-----|---------------|
| 1 | [Name] | [Job] | $XB | $XM | [Advantage] |
...

## Recommended Next Steps

1. **Validate #1 segment** with real user interviews
2. **Generate hypotheses** for top segment (`/research-segment`)
3. **Create development task** based on top segment jobs (`/create-prd`)
```

### B2B Example

```markdown
# B2B Segment Analysis: [Product Name]

**Region**: [US/EU/CIS/global]
**Date**: YYYY-MM-DD
**Depth**: [quick/standard/deep]

## Executive Summary

[2-3 sentences: which segments, which DM roles, why promising]

---

## Segment 1: [Name]
[Full B2B segment card with Business + DM Personal Jobs]

...

## Summary Matrix

| Rank | Segment | DM Role | Business Job | DM Personal Job | SOM |
|------|---------|---------|--------------|-----------------|-----|
| 1 | [Name] | [Role] | [Job] | [Personal motivation] | $XM |
...

## Recommended Next Steps

1. **Validate #1 segment** with real DM interviews
2. **Generate hypotheses** for top segment (`/research-segment`)
3. **Create development task** based on top segment jobs (`/create-prd`)
```
