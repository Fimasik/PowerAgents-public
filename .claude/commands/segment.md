---
description: Select 5 most attractive B2C or B2B segments for product launch using AJTBD methodology (--b2b adds DM personal jobs analysis)
disable-model-invocation: true
allowed-tools: Task, TaskCreate, TaskUpdate, TaskList, TaskGet
argument-hint: [product description] --b2b|--b2c [--url=website] [--region=CIS|US|EU|global] [--depth=quick|standard|deep] [--marketing] [--auto]
---

# Segment Selection Command

Strategic B2C/B2B segment analysis using Advanced Jobs To Be Done (AJTBD)
methodology. {if --b2b: Decision Maker (DM) personal jobs emphasis.}

## Mode Selection (no flag)

If neither flag is given, ask the user which mode applies — do not silently
default to either:

| Use Case | Mode |
|----------|------|
| Consumer product, individual buyers | `--b2c` |
| Business product, company buyers | `--b2b` |
| Prosumer/SMB | `--b2b` (includes DM analysis) |

## Pipeline

| Phase | Agent | Parallelization | Output |
|-------|-------|-----------------|--------|
| 0. Plan | Orchestrator | - | Analysis plan |
| 1. Context Extraction | Orchestrator | - | Product context |
| 2. Web Research | general-purpose | - | Market data |
| 3. Segment Generation | general-purpose | - | 7-10 candidate segments |
| 4. Segment Analysis {if --b2b: + DM Jobs} | general-purpose | **PARALLEL (default)** | Scored segment cards {if --b2b: with DM jobs} |
| 5. Ranking | general-purpose | - | Top 5 segments |
| 6. Output | general-purpose | - | Segment analysis document |

{if --b2b: ## B2B-Specific Considerations

Unlike B2C:
- **Decision Maker (DM)** personal jobs often drive purchase
- **Dual Core Jobs**: Business AND DM personal jobs
- **Big Job**: Often DM's personal motivation (promotion, avoiding blame)
- **Default Region**: US market}

## Arguments

| Arg | Default | Description |
|-----|---------|-------------|
| `[product]` | Required | Product description |
| `--b2b` / `--b2c` | Ask user | Analysis mode (see Mode Selection above) |
| `--url=X` | - | Product website URL for context |
| `--region=X` | US | Market focus: US, EU, CIS, global (CIS rarely relevant for B2C) |
| `--depth=X` | standard | quick (3) / standard (5-7) / deep (10+) |
| `--marketing` | false | Generate ad-ready messaging {if --b2b: (business + personal)} |
| `--auto` | false | No-op: there is no confirmation to skip |

## Context Extraction

Search for product context in:
- `README.md`, `package.json`, `DESIGN_SYSTEM.md`
- Landing page files, marketing materials
- OR `--url` via WebFetch
- OR product description from arguments

Extract: name, description, category, features, positioning.

{if --b2b: Plus look for:
- B2B indicators: pricing tiers, enterprise features, integrations
- Case studies, customer logos}

## Plan

State the plan in at most 3 lines and proceed. Ask only when a required input is missing, and then ask everything in one message.

## Task Creation

**Parallel Mode (Default)**:
```
1. TaskCreate: "Web Research"
2. TaskCreate: "Segment Generation" (blockedBy: [1])
3. TaskCreate: "Segment 1 Analysis" (blockedBy: [2])
4. TaskCreate: "Segment 2 Analysis" (blockedBy: [2])
5. TaskCreate: "Segment 3 Analysis" (blockedBy: [2])
6. TaskCreate: "Segment 4 Analysis" (blockedBy: [2])
7. TaskCreate: "Segment 5 Analysis" (blockedBy: [2])
8. TaskCreate: "Ranking & Selection" (blockedBy: [3,4,5,6,7])
9. TaskCreate: "Output Generation" (blockedBy: [8])
```

Tasks 3-7 run in PARALLEL. {if --b2b: each analysis task is "Segment N
Analysis + DM Jobs".}

## Dispatch to Agent

Stable prefix, variable tail (mode per flag):

```
Agent:
  subagent_type: general-purpose
  model: sonnet
  effort: medium
  prompt: |
    Before anything else: invoke Skill(research-methodology),
    Skill(ajtbd-methodology) and Skill(doc-templates), then Read the
    research-methodology skill's references/segment-selection.md.

    Execute:
    - Web research (if depth=standard/deep)
    - Generate 7-10 segments {if --b2b: each with business + DM jobs}
    - **Parallel analysis**: All segments scored concurrently
    - Rank by weighted attractiveness {if --b2b: business value + DM personal alignment}
    - Output top 5 with detailed cards {if --b2b: + DM motivation analysis}

    Mode: [B2C|B2B]
    Product context: [extracted]
    Region: [region] | Depth: [depth] | Marketing: [yes/no]
```

## Save Output

```
product/research/segments/YYYY-MM-DD_[product-slug]_{b2c|b2b}.md
```

If `--marketing`:
```
product/research/segments/YYYY-MM-DD_[product-slug]_{b2c|b2b}_marketing.md
```

{if --b2b: Marketing output includes:
- Business value messaging
- DM personal value messaging
- B2B channel strategy
- Account-based marketing suggestions
- Deal economics}

## Next Steps

```
/landing-page --segment=[segment-file]
/research-segment [product] [segment-name]
{if --b2c: /pizdej [segment-analysis]}
{if --b2b: /generate-ads --segment=[segment-file] --platform=both}
```

## Integration

```
/segment → Top 5 segments {if --b2b: with DM jobs}
    ↓
/research-segment → Hypotheses for top segment
    ↓
Real interviews → Validate with real users {if --b2b: real DMs} (`/interview`, `/job-graph` are archived — `archive/README.md`)
    ↓
/create-prd → Build for validated segment
```
