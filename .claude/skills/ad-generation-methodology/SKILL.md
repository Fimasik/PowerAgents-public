---
name: ad-generation-methodology
description: Use when building or reviewing ad campaigns ("сделай рекламу", "объявления для Meta", "write Google ads"). AJTBD segment data to creative angles (Four Forces), headline and text templates, import-ready Meta and Google campaign specs.
---

# Ad Generation Methodology

Transform AJTBD segment analysis into platform-ready advertising campaigns.

## Core Principle

**Four Forces → Creative Angles → Platform Specs**

Every effective ad campaign addresses one of the Four Forces that drive switching behavior:

| Force | Ad Angle | Emotional Core |
|-------|----------|----------------|
| **Push** (Current Pain) | Pain angle | Frustration, struggle, wasted time |
| **Pull** (Desired Outcome) | Aspiration angle | Achievement, joy, transformation |
| **Anxiety** (Fear of New) | Reassurance angle | Safety, proof, risk elimination |
| **Habit** (Comfort of Old) | Migration angle | Easy transition, familiar patterns |

## 5-Stage Workflow

### Stage 1: Segment Analysis

**Input**: Segment file from `/segment --b2c` or `--b2b`

**Extract**:
1. **Core Jobs** — What users are trying to accomplish
2. **Big Job** — The overarching goal (emotional + functional)
3. **Four Forces** — Push/Pull/Anxiety/Habit data
4. **Triggers** — When users seek solutions (timing)
5. **Priority Scores** — AJTBD + ODI opportunity scoring
6. **Competitor Positioning** — *optional, if the section exists* — who else the buyer is looking at and what we claim against them → differentiation angles in Stage 3
7. **Key Messages That Resonate** — *optional, if the section exists* — messages already proven on our audience, with their resonance rating → message selection in Stage 3

Items 6-7 are optional inputs: a segment file without those sections runs
unchanged. Extract the rows, not the headings.

**Select Top 3 Jobs** by:
```
Priority = (Importance × Frequency × GAP) / 5
Where GAP = 10 - Satisfaction
```

Focus on HIGH and CRITICAL jobs — the AJTBD Priority thresholds in the `ajtbd-methodology` skill (`SKILL.md` → Prioritization Matrix → Algorithm 1).

### Stage 2: Funnel Selection

Map user intent to platform objectives:

| Funnel Stage | User State | Meta Objective | Google Objective |
|--------------|------------|----------------|------------------|
| **Awareness** | Don't know they have problem | Reach, Video Views | Display, YouTube |
| **Consideration** | Exploring solutions | Traffic, Engagement | Search (broad), Discovery |
| **Conversion** | Ready to act | Conversions, App Installs | Performance Max, Search (exact) |
| **Retention** | Past users | Custom Audiences | Customer Match, Remarketing |

**Auto-detect from keywords**:
- "get more users", "brand awareness" → Awareness
- "drive traffic", "increase interest" → Consideration
- "get signups", "purchases", "conversions" → Conversion
- "re-engage", "bring back" → Retention

### Stage 3: Creative Generation

**For each selected job, generate 3-5 positioning angles**:

#### Pain Angle (Push Force)
Maps current frustrations to ad messaging.

**Structure**:
```
HOOK: Identify the pain ("Tired of [frustration]?")
AGITATE: Amplify consequences ("Every [frequency], you [negative outcome]")
SOLVE: Introduce solution ("Finally, [product] [benefit]")
```

#### Aspiration Angle (Pull Force)
Maps desired outcomes to transformation messaging.

**Structure**:
```
HOOK: Paint the vision ("Imagine [desired state]")
PROOF: Make it tangible ("[Specific result] in [timeframe]")
PATH: Show the way ("[Product] helps you [achieve]")
```

#### Reassurance Angle (Anxiety Force)
Addresses fears about switching.

**Structure**:
```
HOOK: Acknowledge concern ("Worried about [anxiety]?")
NEUTRALIZE: Provide proof ("[Social proof/guarantee/testimonial]")
INVITE: Low-risk entry ("Try free for [period]" / "Cancel anytime")
```

#### Migration Angle (Habit Force)
Makes transition feel familiar and easy.

**Structure**:
```
HOOK: Validate current behavior ("You already [habit]")
BRIDGE: Show natural evolution ("Now do it [better/faster/easier]")
EASE: Minimize friction ("Takes 2 minutes to start")
```

#### Using the two optional inputs

When **Competitor Positioning** came through from Stage 1, add a differentiation
angle per notable named competitor — the buyer is comparing, and an angle that
never names the comparison leaves them to make it alone. Use the row's own
"their position" and our differentiation as the contrast; do not invent a
competitor claim the table does not carry.

**These are additional to the 3-5, and the 3-5 governs what launches, not what
exists.** A job with four named competitors legitimately yields nine or ten
angles; that is a creative pool, not a launch set. Pick 3-5 to run and hold the
rest for the refresh rotation in Stage 5 — running every angle at once splits
the budget below the volume needed to read any of them, which is how a campaign
generates twelve results and zero conclusions.

When **Key Messages That Resonate** came through, a HIGH-resonance message takes
priority over freshly generated copy addressing the same Force. It was measured
on our audience; new copy is a guess. Generate around it, not past it.

Both are optional by construction. Absent, Stage 3 runs exactly as above.

### Stage 4: Platform Configuration

#### Meta Ads Structure
```
Campaign (Objective)
├── Ad Set 1 (Audience: Interest-based)
│   ├── Ad 1a (Pain angle - Image)
│   ├── Ad 1b (Pain angle - Video)
│   └── Ad 1c (Aspiration angle - Image)
├── Ad Set 2 (Audience: Lookalike)
│   ├── Ad 2a (Pain angle)
│   └── Ad 2b (Reassurance angle)
└── Ad Set 3 (Audience: Retargeting)
    └── Ad 3a (Migration angle)
```

#### Google Ads Structure
```
Campaign (Performance Max / Search)
├── Ad Group 1 (Core Job keywords)
│   ├── RSA 1 (Pain headlines + descriptions)
│   └── RSA 2 (Aspiration headlines + descriptions)
├── Ad Group 2 (Trigger keywords)
│   └── RSA 3 (Contextual headlines)
└── Negative Keywords (Brand protection, irrelevant)
```

### Stage 5: Output Generation

Generate complete campaign package:

1. **Campaign Brief** — Human-readable overview
2. **Platform Specs** — Import-ready configurations
3. **Visual Briefs** — AI prompts + designer instructions
4. **Testing Plan** — A/B sequence with hypotheses
5. **Automation Rules** — Pause/scale triggers

## Budget Allocation Framework

| Weekly Budget | Strategy | Platform Split |
|---------------|----------|----------------|
| $50 | Explore | 100% one platform |
| $100 | Validate | 70/30 or A/B test |
| $200 | Optimize | Winners + expand |
| $500+ | Scale | Multi-platform, retargeting |

### Budget by Funnel Stage

| Stage | Min Daily | Recommended |
|-------|-----------|-------------|
| Awareness | $5 | $20-50 |
| Consideration | $10 | $30-75 |
| Conversion | $15 | $50-100+ |
| Retention | $5 | $20-50 |

## Automation Rules

### Pause Triggers
- CTR < 0.5% after 1000 impressions
- CPA > 2x target after $50 spend
- Relevance Score < 4 (Meta)
- Quality Score < 5 (Google)

### Scale Triggers
- CTR > 2% sustained 3+ days
- CPA < 0.7x target
- ROAS > 2x for 7 days

### Iteration Rules
- No winning creative after $100 → Refresh angles
- One platform outperforms 2x → Reallocate budget
- Fatigue (CTR declining 20%+) → New creative batch

## Quality Checklist

Before finalizing campaign:

- [ ] Each angle maps to a specific Force from segment data
- [ ] Headlines under 40 characters
- [ ] Primary text under 125 characters
- [ ] Descriptions under 90 characters (Google)
- [ ] Visual briefs include mood, style, format specs
- [ ] Testing plan has measurable hypotheses
- [ ] Automation rules use actual performance thresholds
- [ ] Budget recommendations align with funnel stage


## Reference Files (progressive disclosure)

MANDATORY ROUTING: before executing a task in this domain, use the Read tool on the matching references/ file below — the hub overview alone is NOT sufficient for execution. Do not preload files the task does not need.

| File | When to read |
|------|--------------|
| `references/campaign-workflow.md` | Full campaign generation run (/generate-ads): context, steps, A/B design, output |
| `references/creative-templates.md` | Headline/primary text/description templates by angle |
| `references/meta-specs.md` | Meta campaign structure, audience JSON, creative specs |
| `references/google-specs.md` | Google campaign structure, keywords, RSA/PMax specs |
