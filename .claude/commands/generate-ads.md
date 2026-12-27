---
description: Generate Meta and Google ad campaigns from AJTBD segment data
disable-model-invocation: true
allowed-tools: Task, TaskCreate, TaskUpdate, TaskList, TaskGet
argument-hint: [--segment=PATH] [--platform=meta|google|both] [--funnel=awareness|consideration|conversion|retention] [--budget=N] [--research]
---

# Generate Ads Command

Generate platform-ready advertising campaigns from AJTBD segment analysis.

## Pipeline

| Phase | Agent | Gate | Output |
|-------|-------|------|--------|
| 0. Input Resolution | Orchestrator | Segment data validated | Segment context |
| 1. Configuration | Orchestrator | Platform + funnel selected | Campaign config |
| 2. Creative Generation | general-purpose | Copy quality check | Ad copy + visuals |
| 3. Platform Specs | general-purpose | Platform compliance | Campaign files |
| 4. Output | Orchestrator | Files created | Campaign directory |

## Arguments

| Flag | Effect |
|------|--------|
| `--segment=PATH` | Path to segment file (from `/segment --b2c` or `--b2b`) |
| `--platform=X` | meta / google / both (default: ask) |
| `--funnel=X` | awareness / consideration / conversion / retention (default: detect) |
| `--budget=N` | Weekly budget in USD for recommendations |
| `--research` | Include web search for current platform trends |

## Input Resolution

1. If `--segment` provided → Read file
2. If no segment → Search `product/research/segments/` for recent files
3. If not found → Ask for product + audience

Extract from segment:
- Core Jobs
- Big Job
- Four Forces (Push/Pull/Anxiety/Habit)
- Triggers
- Competitor Positioning — **optional**, only if the segment file has that section
- Key Messages That Resonate — **optional**, only if the segment file has that section

Validate: At least one Core Job and Four Forces present.

The two optional sections are not part of that gate. A segment file without them
runs exactly as before; a segment file with them gets differentiation angles and
proven messages it would otherwise have thrown away. Extract the **row content**,
not just the heading — a heading forwarded to the agent carries no information.

## Configuration

### Funnel Detection
Scan segment for keywords:
- Awareness: "don't know", "unaware"
- Consideration: "comparing", "exploring"
- Conversion: "ready to", "need now"
- Retention: "previous users", "churned"

If unclear, ask user.

### Platform Selection
If not specified, ask:
- Meta (Facebook + Instagram) — B2C, visual
- Google (Search + PMax) — Intent capture
- Both — Full coverage

## Dispatch to Agent

Stable prefix, variable tail:

```
Agent:
  subagent_type: general-purpose
  model: sonnet
  effort: medium
  prompt: |
    Before anything else: invoke Skill(ad-generation-methodology),
    Skill(analytics-methodology) and Skill(doc-templates), then Read the
    ad-generation-methodology skill's references/campaign-workflow.md.

    Generate:
    - 3-4 positioning angles from Four Forces
    - Headlines, primary texts, descriptions per angle
    - Visual briefs (DALL-E + Midjourney + designer)
    - Platform-specific specs
    - Testing plan

    Segment data (jobs, forces, triggers): [data]
    Competitor Positioning (if present — the table rows, not the heading): [rows]
    Key Messages That Resonate (if present — the table rows, not the heading): [rows]
    Platform(s): [selected] | Funnel stage: [stage] | Budget tier: [tier]
```

## Web Research (if --research)

Search for:
- "[Platform] Ads updates 2026"
- "[Industry] ad benchmarks"
- Competitor ad analysis

Incorporate into budget recommendations and creative.

## Save Output

```
product/marketing/campaigns/YYYY-MM-DD_[product]_[segment]/
  ├── campaign-brief.md (human-readable overview)
  ├── meta-ads/ (if selected)
  │   ├── campaign-structure.md
  │   ├── audiences.json
  │   └── creatives/
  ├── google-ads/ (if selected)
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

## Next Steps

After campaign runs:
```
/hypothesis validate H-NNN product/campaign-results/YYYY-MM-DD_[campaign].md
```

## Integration

```
/segment --b2c → Segment file
    ↓
/generate-ads --segment=[file]
    ↓
Upload to platforms (external)
    ↓
/hypothesis validate → Close the loop
```
