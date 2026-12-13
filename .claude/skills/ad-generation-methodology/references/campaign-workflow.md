# Campaign Generation Run

Force → angle mapping comes from the hub (`SKILL.md`); copy templates and platform
formats from the other `references/` files.

## Context Awareness

When invoked in a project directory, analyze:
- Existing marketing materials (if any)
- Product documentation to understand offerings
- Target audience indicators (user personas, market research)
- Competitor analysis documents

## Campaign Generation Workflow

1. **Load segment data** — Extract Core Jobs, Big Job, Four Forces, Triggers
2. **Generate 3-4 positioning angles** from Four Forces
3. **Create headlines, texts, descriptions** per angle using `references/creative-templates.md`
4. **Generate visual briefs** — AI prompts + designer briefs
5. **Format for platforms** — Meta JSON + Google CSV using platform specs
6. **Include A/B test structure** — 2 variants per angle minimum

## Platform Output Specs

**Meta**: Campaign → Ad Sets (by audience) → Ads (by creative)
- JSON format: `references/meta-specs.md`

**Google**: Campaign → Ad Groups (by keywords) → Ads (RSA/PMax)
- CSV format: `references/google-specs.md`

## A/B Test Design

For each angle, create:

| Variant | Hypothesis | Metric | Success Threshold |
|---------|-----------|--------|-------------------|
| A (control) | [baseline] | CTR | - |
| B (test) | [change] | CTR | +20% vs control |

## Output Expectations

Provide actionable recommendations with:
- Clear rationale for each suggestion
- Specific examples and messaging samples
- Implementation priorities (quick wins vs. long-term)
- Metrics to track success
