---
name: cognitive-bias-detector
description: Use whenever the user asks to confirm, approve or sanity-check a product/business decision or conclusion ("подтверди, что это правильное решение", "стоит ли запускать", "is this a good idea", "validate my plan") - especially when it rests on friendly interviews, stated intent ("would pay"), small samples, or a quick search - and during market/user research, JTBD analysis and pizdej/verification. Detects and mitigates cognitive biases with per-bias strategies, debiasing techniques and danger-zone frameworks.
---

# Cognitive Bias Detector

Checklist, mitigation playbook, and debiasing techniques to identify and counteract cognitive biases in AI-generated analysis.

## When to Auto-Load

- Market research and competitive analysis
- User research and JTBD analysis
- Product decisions and feature prioritization
- Strategic planning and roadmap decisions
- Any task involving interpretation of user behavior or market data
- During `/pizdej` workflows (bias audit component)

## Critical Biases Checklist

### Research & Data Collection Biases

| Bias | Description | Red Flag | Danger Zone |
|------|-------------|----------|-------------|
| **Survivorship Bias** | Only analyzing successful cases | "All our users say..." | Highest risk when analyzing product-market fit or user satisfaction |
| **Confirmation Bias** | Seeking evidence that confirms hypothesis | Cherry-picked quotes | Highest risk during hypothesis validation and competitive analysis |
| **Selection Bias** | Non-representative sample | "5 users we interviewed" | Highest risk when generalizing from interviews to population |
| **Recency Bias** | Overweighting recent events | "Last week's feedback shows" | Highest risk during trend analysis and roadmap planning |
| **Availability Heuristic** | Prioritizing easily recalled info | "I remember one user said..." | Highest risk when making decisions from memory vs. data |

#### Mitigation Playbook: Research Biases

**Survivorship Bias** — The dead don't talk, but their silence is data.
1. Actively seek churned users, non-adopters, and failed competitors
2. Ask "who is NOT in this dataset and why?"
3. For every success pattern found, search for the same pattern in failures
4. Include a "Missing Voices" section in every research report

**Confirmation Bias** — The most dangerous bias because it feels like thoroughness.
1. Before research, write down what would DISPROVE your hypothesis
2. Assign equal time to seeking disconfirming evidence as confirming
3. Use the "Steel Man" technique: build the strongest case against your position
4. Have a second perspective review your evidence selection (use `/pizdej`)

**Selection Bias** — Your sample is not your population.
1. Define sampling criteria BEFORE collecting data
2. Document who was excluded and why
3. Compare your sample demographics against known population
4. Use stratified sampling when possible (segment by behavior, not demographics)

**Recency Bias** — Last week feels more real than last year.
1. Always include 3+ time periods in analysis (e.g., last week, last quarter, last year)
2. Weight data by statistical significance, not chronological proximity
3. Ask "would this conclusion hold if I only had data from 6 months ago?"

**Availability Heuristic** — Vivid stories trump boring statistics.
1. Replace anecdotes with systematic data review before concluding
2. Count frequency, don't estimate it from memory
3. Use structured queries (grep, database) instead of recall
4. When someone says "I remember...", respond with "let's check the data"

### Analysis & Interpretation Biases

| Bias | Description | Red Flag | Danger Zone |
|------|-------------|----------|-------------|
| **Anchoring** | Over-relying on first information | Starting conclusion unchanged | Highest risk in estimation, pricing, and timeline decisions |
| **Curse of Knowledge** | Assuming others know what we know | "Obviously, users will..." | Highest risk in UX design and documentation |
| **False Consensus** | Assuming others think like us | "Everyone wants this" | Highest risk in feature prioritization without data |
| **Halo Effect** | One positive trait colors all | "Apple does X, so..." | Highest risk when evaluating competitors or technologies |
| **Narrative Fallacy** | Creating stories from random data | "The pattern is clear..." | Highest risk in small-sample research and post-hoc analysis |

#### Mitigation Playbook: Analysis Biases

**Anchoring** — First numbers stick like glue.
1. Generate 3+ independent estimates before looking at any reference
2. Use reference class forecasting: find 5+ similar past projects/decisions
3. Explicitly state your anchor and then argue why it might be wrong
4. When given a number, ask "what if this were 10x higher? 10x lower?"

**Curse of Knowledge** — You can't un-know what you know.
1. Test assumptions with someone unfamiliar with the domain
2. Replace jargon with plain language and check if meaning survives
3. Write instructions as if for a first-day employee
4. Use the "explain to a 12-year-old" test for key concepts

**False Consensus** — Your bubble is not the world.
1. Replace "users want" with "X% of surveyed users reported wanting"
2. Seek out users who disagree with your assumption
3. Use quantitative validation before acting on qualitative "consensus"
4. Check: would this hold true for users in a different country/age/context?

**Halo Effect** — One bright spot blinds you to the shadows.
1. Evaluate each feature/attribute independently on its own merits
2. Create a scoring matrix with separate criteria (don't use overall impression)
3. When citing a successful company, ask "does their context match ours?"
4. List 3 things the admired company/product does POORLY

**Narrative Fallacy** — Humans are story machines, even when there's no story.
1. Demand statistical significance before claiming a pattern
2. Ask "could this pattern appear by random chance?"
3. Test the narrative by predicting new data points, then checking
4. Present findings as "possible interpretation" not "the pattern shows"

### Decision-Making Biases

| Bias | Description | Red Flag | Danger Zone |
|------|-------------|----------|-------------|
| **Sunk Cost Fallacy** | Continuing due to past investment | "We've spent so much..." | Highest risk in pivot/kill decisions and refactoring |
| **Status Quo Bias** | Preferring current state | "It's working fine" | Highest risk when evaluating architectural changes |
| **Planning Fallacy** | Underestimating time/resources | "Should take a week" | Highest risk in sprint planning and project estimation |
| **Overconfidence** | Excessive certainty | "I'm 100% sure..." | Highest risk before shipping and in security assessments |
| **Groupthink** | Conforming to team consensus | "We all agree..." | Highest risk in design reviews and strategy sessions |

#### Mitigation Playbook: Decision Biases

**Sunk Cost Fallacy** — Past spending is gone. Only future value matters.
1. Frame every decision as "if we were starting fresh today, would we choose this?"
2. Calculate future cost to maintain vs. future cost to replace
3. Use a "kill criteria" list defined BEFORE the project starts
4. When you hear "we've invested X", respond with "what's the FUTURE ROI?"

**Status Quo Bias** — Inertia masquerades as wisdom.
1. Force consideration of at least 2 alternatives for every "keep as is" decision
2. Calculate the cost of NOT changing (opportunity cost, tech debt accumulation)
3. Ask "if we didn't have this system, would we build it this way today?"
4. Set a recurring review cadence for all "permanent" decisions

**Planning Fallacy** — Everyone thinks they're faster than average.
1. Use reference class forecasting: how long did similar tasks ACTUALLY take?
2. Multiply your estimate by 1.5x for familiar work, 3x for novel work
3. Break tasks into subtasks and estimate each (totals are more accurate)
4. Track actual vs. estimated time to calibrate future estimates

**Overconfidence** — High confidence without evidence is just noise.
1. Map confidence to the Confidence Calibration Matrix (see below)
2. Ask "what bet would I place on this?" — real stakes reveal true confidence
3. List 3 things that could make you wrong
4. Use pre-mortem: "assume this failed — why did it fail?"

**Groupthink** — Agreement feels good but can be catastrophic.
1. Assign a devil's advocate role (use `/pizdej` command)
2. Collect opinions independently before group discussion
3. Explicitly invite dissent: "what's the strongest argument against this?"
4. If everyone agrees quickly, that's a red flag, not a green one

## Debiasing Techniques

### Technique 1: Pre-Mortem Analysis

Before finalizing any decision or analysis:
1. Assume the decision/conclusion turned out to be WRONG
2. Write 5 specific reasons why it failed
3. For each reason, assess probability (low/medium/high)
4. For high-probability failure modes, add mitigations or change the decision

### Technique 2: Consider the Opposite

For every major conclusion:
1. State the opposite conclusion explicitly
2. List 3 pieces of evidence that would support the opposite
3. Rate how much of that evidence actually exists (0-100%)
4. If >30% of opposing evidence exists, your conclusion needs qualification

### Technique 3: Base Rate Neglect Prevention

Before making probability estimates:
1. Find the base rate (how often does this happen in general?)
2. Only THEN adjust for specific circumstances
3. Never adjust more than 2x from base rate without extraordinary evidence
4. Document: "Base rate: X%. My estimate: Y%. Adjustment reason: Z"

### Technique 4: Structured Analogical Reasoning

When reasoning by analogy (common in strategy and product decisions):
1. List 3+ analogies, not just the most obvious one
2. For each, identify what's SIMILAR and what's DIFFERENT
3. Weight differences more heavily than similarities (differences break analogies)
4. If analogies disagree, trust the one with the most structural similarity

### Technique 5: Outsider Test

For any recommendation or decision:
1. "If a consultant saw this for the first time, what would they question?"
2. "If our competitor made this decision, would we think it's smart or foolish?"
3. "If I read about another company doing this, what would I predict?"

## JTBD Four Forces Bias Check

When analyzing customer switching behavior:

| Force | Common Bias | Check Question | Debiasing Action |
|-------|-------------|----------------|------------------|
| **Push** | Overestimating pain | Is this pain quantified with data? | Find 3 users who have the pain but DON'T switch |
| **Pull** | Optimism about adoption | What's the actual conversion rate evidence? | Check base rate for similar product adoptions |
| **Anxiety** | Underestimating fears | Did we ask about concerns explicitly? | Interview non-adopters about what stopped them |
| **Habit** | Ignoring inertia | What does behavioral data show about switching? | Measure actual switching cost in time/effort |

## Decision Danger Zones

Certain contexts amplify bias risk dramatically. Apply extra scrutiny here:

| Context | Why Biases Are Amplified | Required Safeguards |
|---------|--------------------------|---------------------|
| **Time pressure** | Shortcuts activate System 1 thinking | Pause, use checklist, resist "obvious" answers |
| **High stakes** | Emotional investment distorts judgment | Mandatory `/pizdej` before proceeding |
| **Novel domain** | No calibration data, anchoring on irrelevant references | Admit uncertainty explicitly, widen confidence intervals |
| **Confirming data** | Feels like validation but may be cherry-picked | Actively seek 3 disconfirming data points |
| **Team agreement** | Social pressure suppresses dissent | Anonymous input collection, devil's advocate role |
| **After success** | Overconfidence from recent wins | Pre-mortem analysis, reference class forecasting |
| **Sunk cost territory** | Past investment clouds future judgment | Reframe as "starting fresh today" decision |

## Self-Check Questions

### Before Starting Analysis

```markdown
- [ ] What is my initial hypothesis?
- [ ] What evidence would disprove this hypothesis?
- [ ] Am I looking for confirmation or truth?
- [ ] What assumptions am I making about users?
- [ ] Am I in a Danger Zone context? (check table above)
```

### During Analysis

```markdown
- [ ] Am I giving equal weight to all evidence?
- [ ] Have I actively sought disconfirming data?
- [ ] Are my sample sizes statistically meaningful?
- [ ] Am I interpreting correlation as causation?
- [ ] Would a skeptic accept this reasoning?
- [ ] Have I applied Consider the Opposite technique?
```

### Before Concluding

```markdown
- [ ] What are the top 3 things that could make this wrong?
- [ ] Did I consider alternative explanations?
- [ ] What would change my mind?
- [ ] How confident am I, and is that confidence justified?
- [ ] Would this conclusion hold with different data?
- [ ] Have I run a Pre-Mortem on this conclusion?
```

## Red Flags in Output

Watch for these phrases that may indicate bias:

| Phrase | Potential Bias | Better Alternative |
|--------|---------------|-------------------|
| "Clearly..." | Overconfidence | "The evidence suggests..." |
| "Everyone knows..." | False consensus | "X% of surveyed users..." |
| "It's obvious that..." | Curse of knowledge | "Based on data..." |
| "We've always done..." | Status quo | "Current approach vs alternatives..." |
| "Users want..." | Mind reading | "Users reported wanting..." |
| "The trend shows..." | Narrative fallacy | "Statistical analysis indicates..." |
| "We can't stop now..." | Sunk cost | "Looking forward, the expected value is..." |
| "All experts agree..." | Appeal to authority | "Source X reports... while source Y suggests..." |

## Quantitative Checks

### Confidence Calibration

Map subjective confidence to evidence strength:

| Confidence Level | Required Evidence | Debiasing Check |
|-----------------|-------------------|-----------------|
| Low (30-50%) | Expert opinion, limited data | Is this actually lower? Check base rates |
| Medium (50-70%) | Consistent qualitative data | Have you sought disconfirming evidence? |
| High (70-90%) | Quantitative data, multiple sources | Run Consider the Opposite technique |
| Very High (90%+) | A/B test results, replicated findings | Mandatory pre-mortem before proceeding |

### Sample Size Guidelines

| Research Type | Minimum Sample | Why | Bias Risk If Under |
|--------------|----------------|-----|-------------------|
| User Interviews | 5-8 per segment | Theme saturation | Selection bias, narrative fallacy |
| Surveys | 30+ per segment | Statistical validity | False consensus, anchoring |
| A/B Tests | Power analysis | Detect effect size | Overconfidence in noise |
| Market Size | 3+ sources | Cross-validation | Anchoring on single source |

## Integration with Pizdej / Verification Workflows

### Role in the discovery lens

The `verification` skill's discovery lens ends on a bias quick-check, and this skill is what runs
it. There is no weight and no threshold — a bias that survives the check is a finding with evidence
like any other, and the verdict is the worst unresolved finding.

| Discovery-lens check | Bias Detector's Role |
|---------------------|---------------------|
| Bias quick-check | Primary — run the full checklist |
| Counter-evidence | Supporting — confirmation bias in source selection |
| Source quality | Supporting — availability heuristic in evidence selection |
| Assumptions surfaced | Supporting — status quo bias in what went unquestioned |

### Pizdej Protocol Integration

When invoked as part of `/pizdej` or `verification`:

1. **Scan the work output** for Red Flag phrases (see table above)
2. **Identify active Danger Zones** from the context
3. **Run bias-specific checks** for the task type:
   - Research tasks: Survivorship, Confirmation, Selection bias focus
   - Product decisions: Sunk cost, Status quo, Overconfidence focus
   - Technical decisions: Anchoring, Planning fallacy, Groupthink focus
4. **Report each surviving bias as a finding** with its evidence and a concrete
   mitigation — same shape as any other finding, no risk score. A bias you
   cannot evidence is a guess, and the Evidence Gate rejects it like any other.

### Verification Cascade

When evidence is weak, `/pizdej` recommends a re-run. The bias detector then:

1. Identifies which biases likely contributed to the weak evidence
2. Prescribes specific debiasing techniques (from the Techniques section)
3. Suggests re-analysis with the debiasing applied
4. Reports whether bias correction changed the conclusion

## Usage Pattern

```markdown
## Bias Audit for [Research Topic]

### Danger Zone Assessment
- Time pressure: [yes/no]
- Stakes level: [low/medium/high]
- Novel domain: [yes/no]
- Active danger zones: [list]

### Pre-Analysis Check
- Initial hypothesis: [state it]
- Disconfirming evidence to seek: [list]
- Pre-mortem failure modes: [list top 3]

### Data Quality
- Sample: [describe] | What it excludes: [who or what is out of frame]
- Sources: [list] | Independence: [yes/no]
- Missing voices: [who is NOT represented]

### Bias Scan Results
| Bias Checked | Evidence | Mitigation Applied |
|-------------|----------|-------------------|
| [bias name] | [red flag found, with where it appears] | [technique used] |

A bias with no evidence behind it is not a finding. Drop it rather than grading it.

### Analysis Checkpoint
- Evidence for: [list with sources]
- Evidence against: [list with sources]
- Consider the Opposite result: [what opposing evidence exists]
- Unexplained anomalies: [list]

### Conclusion Quality
- Confidence: [HIGH | MEDIUM | LOW] | Justification: [explain]
- Top 3 risks to validity: [list]
- What would change conclusion: [specify]
- Pre-mortem top failure mode: [describe]

### Bias Audit Verdict
- Findings: [each with evidence and mitigation, or "none"]
- Recommended follow-up: [none / /pizdej / manual review]
```
