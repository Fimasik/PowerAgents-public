# Campaign Results Template

Structured template for recording advertising campaign results and integrating them with AJTBD hypotheses.

## When to Use

- After each A/B testing stage
- When analyzing advertising campaign results
- Before running `/learn` on marketing data
- When updating hypothesis status

## File Location

```
product/campaign-results/YYYY-MM-DD_[campaign-name].md
```

---

## Campaign Results Template

```markdown
# Campaign Results: [Campaign Name]

**Date**: YYYY-MM-DD
**Project**: [Project Name]
**Hypothesis File**: `product/hypotheses/H-NNN_[slug].md`
**Stage**: [Exploration | Validation | Optimization | Scale]

---

## 1. Campaign Setup

### Platform & Budget
| Field | Value |
|-------|-------|
| Platform | [Facebook / Google / TikTok / ...] |
| Total Budget | $[X] |
| Duration | [X] days |
| Objective | [Traffic / Conversions / Awareness] |

### Variants Tested

| Variant | Angle | Budget | Hypothesis |
|---------|-------|--------|------------|
| A | [Pain-focused] | $[X] | M1: [hypothesis name] |
| B | [Gain-focused] | $[X] | M2: [hypothesis name] |
| C | [Social proof] | $[X] | M3: [hypothesis name] |

### Target Audience
- **Demographics**: [age, gender, location]
- **Interests**: [list]
- **Behaviors**: [list]
- **Exclusions**: [list]

---

## 2. Raw Results

### Per-Variant Metrics

| Metric | Variant A | Variant B | Variant C | Baseline |
|--------|-----------|-----------|-----------|----------|
| Impressions | [X] | [X] | [X] | — |
| Clicks | [X] | [X] | [X] | — |
| CTR | [X]% | [X]% | [X]% | [X]% |
| CPC | $[X] | $[X] | $[X] | $[X] |
| Conversions | [X] | [X] | [X] | — |
| CVR | [X]% | [X]% | [X]% | [X]% |
| CPA | $[X] | $[X] | $[X] | $[X] |
| ROAS | [X] | [X] | [X] | [X] |

### Statistical Significance

| Comparison | Confidence | Significant? |
|------------|------------|--------------|
| A vs B | [X]% | [Yes/No] |
| A vs C | [X]% | [Yes/No] |
| B vs C | [X]% | [Yes/No] |

---

## 3. Analysis

### Winner Determination

**Winner**: Variant [X] — [Angle name]

**Why**:
- Primary metric ([CTR/CPA/ROAS]): [X]% better than alternatives
- Secondary metric: [observation]
- Statistical confidence: [X]%

### Hypothesis Validation

| Hypothesis | Tested Angle | Result | Confidence | New Status |
|------------|--------------|--------|------------|------------|
| M1: [name] | Pain-focused | [VALIDATED / INVALIDATED / INCONCLUSIVE] | [X]% | [GREEN/RED/YELLOW] |
| M2: [name] | Gain-focused | [VALIDATED / INVALIDATED / INCONCLUSIVE] | [X]% | [GREEN/RED/YELLOW] |
| M3: [name] | Social proof | [VALIDATED / INVALIDATED / INCONCLUSIVE] | [X]% | [GREEN/RED/YELLOW] |

### Validation Criteria Used

| Hypothesis | Validated if | Invalidated if | Actual |
|------------|--------------|----------------|--------|
| M1 | CTR > 2% + CPA < $[X] | CTR < 1% OR bounce > 80% | [result] |
| M2 | CTR > 2% + conversions > 0 | CTR < 1% OR no conversions | [result] |

---

## 4. Insights

### What We Learned About the Job

**Confirmed**:
- [Insight 1]: [Evidence from campaign data]
- [Insight 2]: [Evidence]

**Surprised Us**:
- [Unexpected finding]: [What this might mean]

**Still Unclear**:
- [Question]: [What we need to test next]

### Audience Insights

**Best Performing Segments**:
| Segment | CTR | CPA | Notes |
|---------|-----|-----|-------|
| [Age group] | [X]% | $[X] | [observation] |
| [Interest] | [X]% | $[X] | [observation] |

**Underperforming Segments**:
| Segment | CTR | CPA | Hypothesis Why |
|---------|-----|-----|----------------|
| [Segment] | [X]% | $[X] | [theory] |

---

## 5. Hypothesis Update

### Updated Hypothesis Status

```markdown
## Hypothesis M1: [Name]

**Previous Status**: [YELLOW] READY TO TEST
**New Status**: [GREEN] VALIDATED / [RED] INVALIDATED / [YELLOW] NEEDS MORE DATA

**Evidence**:
- Campaign: [this campaign]
- Result: [summary]
- Statistical confidence: [X]%

**Updated Statement** (if needed):
"[Refined hypothesis based on learnings]"
```

### Hypotheses to Iterate

| Original Hypothesis | Learning | New Hypothesis |
|---------------------|----------|----------------|
| [M1 original] | [what changed] | [M1 v2] |

---

## 6. Next Actions

### Immediate (this week)

| Action | Type | Budget | Goal |
|--------|------|--------|------|
| [Scale winner] | Campaign | $[X] | Validate repeatability |
| [Test variation] | A/B | $[X] | Optimize angle |

### Follow-up (next sprint)

| Action | Type | Dependency |
|--------|------|------------|
| [New segment test] | Campaign | Winner confirmed |
| [Update hypothesis file] | Documentation | This analysis |

### For /learn Integration

**Pattern to Extract** (if success):
- What worked: [specific approach]
- Context: [when this applies]
- Reproducible: [Yes/Conditions]

**Rule to Create** (if failure):
- What failed: [specific issue]
- Root cause: [analysis]
- Prevention: [check to add]

---

## 7. Files to Update

| File | Update | Status |
|------|--------|--------|
| `product/hypotheses/H-NNN_[slug].md` | Status via `/hypothesis validate` (never edit status by hand) | [ ] |
| `product/research/segments/YYYY-MM-DD_[segment]_marketing.md` | Update angles | [ ] |
| `product/lessons/INDEX.md` | Add if pattern/rule created | [ ] |

---

## Appendix: Raw Data

<details>
<summary>Platform Export</summary>

[Paste raw data from ad platform here]

</details>

<details>
<summary>Screenshot Evidence</summary>

[Links to screenshots or images]

</details>
```

---

## Quick Fill Guide

### Minimum Required Fields

For quick recording, fill at minimum:

1. **Setup**: Platform, Budget, Variants tested
2. **Results**: CTR, CPA per variant
3. **Winner**: Which variant won and why
4. **Hypothesis Status**: Updated status for each tested hypothesis
5. **Next Action**: What to do next

### Validation Decision Tree

```
CTR > baseline AND conversions > 0?
├── YES → Check CPA
│   ├── CPA < target → [GREEN] VALIDATED
│   └── CPA > target → [YELLOW] NEEDS OPTIMIZATION
└── NO → Check sample size
    ├── Sample < 1000 impressions → [YELLOW] INCONCLUSIVE
    └── Sample > 1000 → [RED] INVALIDATED
```

### Status Meanings

| Status | Label | Meaning | Next Step |
|--------|-------|---------|-----------|
| VALIDATED | [GREEN] | Hypothesis confirmed | Scale or optimize |
| INVALIDATED | [RED] | Hypothesis wrong | Iterate or drop |
| INCONCLUSIVE | [YELLOW] | Not enough data | More budget or different test |
| NEEDS OPTIMIZATION | [ORANGE] | Right direction, wrong execution | Tweak and retest |

---

## Integration with /learn

After filling this template, run:

```bash
/learn product/campaign-results/YYYY-MM-DD_[campaign].md
```

/learn will automatically:
1. Extract patterns from successful campaigns
2. Create prevention rules from failures
3. Update INDEX.md
4. Suggest methodology changes
