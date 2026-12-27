---
description: Generate AJTBD hypotheses through web research and automated self-interviews with AI personas
disable-model-invocation: true
allowed-tools: Task, TaskCreate, TaskUpdate, TaskList, TaskGet
argument-hint: [product] [segment] [--count=N] [--depth=quick|standard|deep] [--marketing] [--auto]
---

# Research Segment Command

Generate AJTBD hypotheses for validation through web research and AI simulation.

## Known Limitation

This tool generates **HYPOTHESES for research**, NOT validated insights.

Output REQUIRES validation through real interviews before use for marketing or product decisions (script: `ajtbd-methodology`; `/interview` is archived — `archive/README.md`).

## Purpose

Bootstrap research phase:
1. Research real user statements online
2. Synthesize personas from found data
3. Conduct AJTBD self-interviews to structure hypotheses
4. Extract hypotheses with validation priority
5. Form research plan for real interviews

## Arguments (Claude Code 2.1.19+)

| Arg | Syntax | Description |
|-----|--------|-------------|
| Product | `$0` | Product/feature (required) |
| Segment | `$1` | Target segment (required) |
| Flags | remaining | --count, --depth, --marketing, --auto |

## Pipeline

Phase 0 is the orchestrator; phases 1-5 run inside one dispatched agent.

| Phase | Output |
|-------|--------|
| 0. Plan | Research plan |
| 1. Web Research | Evidence from internet |
| 2. Persona Synthesis | [N] research-backed personas |
| 3. Self-Interviews | AJTBD transcripts |
| 4. Hypothesis Extraction | Prioritized hypotheses |
| 5. Output Generation | Hypothesis report + validation plan |

## Plan

State the plan in at most 3 lines and proceed. Ask only when a required input is missing, and then ask everything in one message.
The plan says the output is hypotheses for validation (NOT actionable insights).

## Dispatch to Agent

One agent runs phases 1-5 (stable prefix, variable tail):

```
Agent:
  subagent_type: general-purpose
  model: sonnet
  effort: medium
  prompt: |
    Before anything else: invoke Skill(research-methodology),
    Skill(ajtbd-methodology) and Skill(doc-templates), then Read the
    research-methodology skill's references/segment-hypotheses.md.

    Execute the full /research-segment flow:
    1. Web research for real user statements
    2. Synthesize personas from evidence
    3. Conduct self-interviews (AI plays both roles)
    4. Extract hypotheses with evidence tags (R/P/E/S)
    5. Calculate validation priority (NOT confidence)
    6. Generate validation plan and save the output files

    Product: [$0]
    Segment: [$1]
    Count: [N] | Depth: [depth] | Marketing: [yes/no]
```

## Validation Priority vs Confidence

**IMPORTANT**: Priority indicates what to validate FIRST, not what is "more correct".

```
Validation Priority = function of:
- Evidence Depth (how well supported)
- Business Impact (if hypothesis true)
- Risk if Wrong (if hypothesis false)
```

| Priority | Action | Method |
|----------|--------|--------|
| CRITICAL | Validate BEFORE decisions | 3-5 real interviews |
| HIGH | Validate in sprint | 2-3 interviews or survey |
| MEDIUM | Include in research | 1-2 interviews |
| LOW | Test through A/B | Cheap experiments |

## Save Output

Hypothesis files (one per top-priority hypothesis, contract in `doc-templates`
`references/hypothesis.md`):
```
product/hypotheses/H-NNN_[hypothesis-slug].md
```

Research evidence:
```
product/research/segments/YYYY-MM-DD_[segment-slug]_research.md
```

If `--marketing`:
```
product/research/segments/YYYY-MM-DD_[segment-slug]_marketing.md
```

Self-interview transcripts:
```
product/auto-interviews/YYYY-MM-DD_[segment-slug]_[persona-name].md
```

## Marketing Output (--marketing flag)

Generates:
- Segment definitions for ad targeting
- Messaging hypotheses (pain/gain/social)
- Test plan with budget tiers
- Progressive validation through campaigns

**Status**: [YELLOW] READY FOR TESTING (not for direct use)

Validation method: A/B tests through ad campaigns.

## Next Steps

```
/generate-ads --segment=[hypotheses-file] → A/B campaign
    ↓
Run campaign (external)
    ↓
/hypothesis validate H-NNN [results] → Binary verdict, status updated
    ↓
/learn → Extract patterns/rules (offered by `/hypothesis validate`)
```

## Flags

| Flag | Effect |
|------|--------|
| `--count=N` | Number of personas (default: 3) |
| `--depth=X` | quick (1-2) / standard (3-5) / deep (7+) sources |
| `--marketing` | Include ad-ready messaging |
| `--auto` | No-op: there is no confirmation to skip |

## Integration

Primary workflow: Marketing Validation
```
/research-segment --marketing → Hypotheses
    ↓
/generate-ads → Campaigns
    ↓
Run A/B test (external)
    ↓
/hypothesis validate H-NNN → Validated/Invalidated
    ↓
Iterate or scale
```

Alternative: Interview Validation
```
/research-segment → Hypotheses
    ↓
Real interviews → Validate with real users (`/interview`, `/job-graph` are archived — `archive/README.md`)
    ↓
/hypothesis validate H-NNN → Binary verdict
```
