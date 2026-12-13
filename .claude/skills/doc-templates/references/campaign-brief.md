# Campaign Brief Template

Use this structure for the `campaign-brief.md` output file.

---

```markdown
# Campaign Brief: [Product] - [Segment]

**Generated**: [YYYY-MM-DD]
**Campaign Type**: [Awareness/Consideration/Conversion/Retention]
**Platforms**: [Meta / Google / Both]
**Weekly Budget**: $[amount]

---

## Executive Summary

[2-3 sentences: What this campaign targets, why, and expected outcome]

---

## Target Segment

**Segment Name**: [Name from segment file]

**Big Job**: [The overarching job this segment is trying to accomplish]

**Core Jobs** (Top 3 by priority):

| Job | Importance | Satisfaction | GAP | Priority |
|-----|------------|--------------|-----|----------|
| [Job 1] | [1-10] | [1-10] | [10-Sat] | [I×F×GAP/5] |
| [Job 2] | [1-10] | [1-10] | [10-Sat] | [I×F×GAP/5] |
| [Job 3] | [1-10] | [1-10] | [10-Sat] | [I×F×GAP/5] |

**Key Triggers** (when they seek solutions):
- [Trigger 1]
- [Trigger 2]
- [Trigger 3]

---

## Four Forces Analysis

| Force | Finding | Ad Implication |
|-------|---------|----------------|
| **Push** (Current Pain) | [What frustrates them] | [How we address in ads] |
| **Pull** (Desired Outcome) | [What they want to achieve] | [How we promise it] |
| **Anxiety** (Fear of New) | [What worries them about switching] | [How we reassure] |
| **Habit** (Comfort of Old) | [Current solutions/behaviors] | [How we ease transition] |

---

## Creative Strategy

### Positioning Angles

| Angle | Primary Message | Emotional Hook |
|-------|-----------------|----------------|
| **Pain** | [Pain-focused message] | [Frustration/struggle] |
| **Aspiration** | [Outcome-focused message] | [Achievement/joy] |
| **Reassurance** | [Trust-focused message] | [Safety/proof] |
| **Migration** | [Ease-focused message] | [Familiarity/simplicity] |

### Creative Distribution

**Meta Ads**:
- Ad Set 1: [Audience] → Pain + Aspiration angles
- Ad Set 2: [Audience] → Reassurance angle
- Ad Set 3: [Audience] → Migration angle

**Google Ads**:
- Ad Group 1: [Keywords] → Pain + Aspiration headlines
- Ad Group 2: [Keywords] → Trigger-based headlines

---

## Platform Configuration

### Meta Ads

**Campaign objective**: [Awareness/Traffic/Conversions/etc.]

**Audiences**:
1. **Interest-based**: [Description]
2. **Lookalike**: [Source + percentage]
3. **Retargeting**: [Window + criteria]

**Placements**: [Feed, Stories, Reels, etc.]

**Budget split**:
- Interest: [%]
- Lookalike: [%]
- Retargeting: [%]

### Google Ads

**Campaign type**: [Performance Max / Search]

**Keywords themes**:
- [Theme 1]: [Example keywords]
- [Theme 2]: [Example keywords]

**Negative keywords**: [Categories to exclude]

**Budget allocation**: [If split across campaigns]

---

## Testing Plan

### Week 1: Creative Testing

| Test | Hypothesis | Success Metric |
|------|------------|----------------|
| Pain vs Aspiration | [Which angle resonates more] | CTR > [X]% |
| [Test 2] | [Hypothesis] | [Metric] |

### Week 2: Audience Testing

| Test | Hypothesis | Success Metric |
|------|------------|----------------|
| Interest vs Lookalike | [Which scales better] | CPA < $[X] |
| [Test 2] | [Hypothesis] | [Metric] |

### Week 3+: Optimization

- Scale winning combinations
- Refresh underperforming creatives
- Expand audiences based on data

---

## Automation Rules

### Pause Triggers
- [ ] CTR < [X]% after [N] impressions
- [ ] CPA > $[X] after $[N] spend
- [ ] [Platform-specific quality metric] < [X]

### Scale Triggers
- [ ] CTR > [X]% sustained [N] days
- [ ] CPA < $[X] with [N]+ conversions
- [ ] ROAS > [X]x for [N] days

### Alert Triggers
- [ ] Budget pacing off by > [X]%
- [ ] Creative fatigue (CTR decline > [X]%)
- [ ] One platform significantly outperforming

---

## Budget Recommendations

| Weekly Budget | Strategy | Expected Results |
|---------------|----------|------------------|
| $50 | Test 1 angle, 1 audience | Learn baseline metrics |
| $100 | A/B test angles | Identify winning creative |
| $200 | Expand to multiple audiences | Scale initial learnings |
| $500+ | Multi-platform, retargeting | Full funnel optimization |

**Recommended starting budget**: $[amount] based on [funnel stage/goals]

---

## Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| CTR | > [X]% | Platform reporting |
| CPC | < $[X] | Platform reporting |
| CPA / Cost per [action] | < $[X] | Conversion tracking |
| ROAS | > [X]x | Revenue / Ad Spend |

---

## Next Steps

1. [ ] Review and approve campaign brief
2. [ ] Upload creatives to platforms
3. [ ] Configure audiences using provided specs
4. [ ] Set up conversion tracking
5. [ ] Launch and monitor for [N] days
6. [ ] Run `/hypothesis validate H-NNN` with results

---

## Files in This Package

```
[campaign-folder]/
├── campaign-brief.md          ← This file
├── meta-ads/
│   ├── campaign-structure.md
│   ├── audiences.json
│   └── creatives/
│       └── [angle folders]
├── google-ads/
│   ├── campaign-structure.md
│   ├── keywords.csv
│   ├── negative-keywords.csv
│   └── responsive-search-ads.md
├── visuals/
│   ├── prompts-dalle.md
│   ├── prompts-midjourney.md
│   └── briefs-designer.md
├── testing-plan.md
├── automation-rules.md
└── budget-recommendations.md
```
```

---

## Usage Notes

- This template is filled by `/generate-ads` based on segment analysis
- All character counts follow platform specs (Meta: 40 headline, 125 primary; Google: 30 headline, 90 description)
- Testing plan should always start with creative testing before audience testing
- Automation rules should be configured in platform before launch
