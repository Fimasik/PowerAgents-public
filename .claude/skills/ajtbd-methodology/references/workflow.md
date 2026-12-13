# AJTBD User Research Workflow

Complete workflow for understanding user jobs and building prioritized job graphs.

## Workflow Decision Tree

Before starting, determine which path fits your situation:

```
What do you have?
├── Nothing yet (new product/market)
│   └── START: /segment --b2c or --b2b
│       → Identifies 5 most attractive segments
│       → Output: product/research/segments/
│
├── Segments identified, need hypotheses
│   └── /research-segment "product" "segment"
│       → Generates testable AJTBD hypotheses
│       → Output: product/hypotheses/H-NNN_*.md
│
├── Hypotheses ready, need validation
│   ├── Budget available → /generate-ads → run campaigns → /hypothesis validate
│   └── No budget → manual interviews: interview-guide.md
│
├── Interview data collected
│   └── Fill job-graph-template.md from the interview notes
│       → Prioritized job graph
│       → Output: the job-graphs folder under product/research
│
└── Job graph ready, need product decisions
    └── roadmap synthesis (general-purpose agent) → /create-prd → /ship
```

## Quick Start Options

### Option A: Full Marketing Workflow (recommended for validation)

```bash
# 1. Generate segment analysis
/segment --b2c "gift app" --depth=deep

# 2. Generate ad campaigns from segment
/generate-ads --segment=product/research/segments/busy-parents.md --platform=both

# 3. Upload creatives to platforms, run campaigns (external)

# 4. Validate hypotheses based on campaign data
/hypothesis validate H-001 product/campaign-results/2025-01-03_pain-vs-gain.md

# 5. Iterate based on validated/invalidated hypotheses
```

**When to use:** You want quantitative validation before building. Best for B2C products with clear advertising channels.

### Option B: Hypothesis-First Approach (fastest to testable ideas)

```bash
# 1. Generate hypotheses with marketing output
/research-segment "gift app" "busy parents" --marketing

# 2. Generate ads from hypotheses
/generate-ads --segment=product/hypotheses/H-001_busy-parents.md

# 3. Run A/B campaign (external) -> record results

# 4. Validate hypotheses based on campaign data
/hypothesis validate H-001 product/campaign-results/2025-01-03_pain-vs-gain.md
```

**When to use:** You already know your segment and want to test specific job hypotheses quickly.

### Option C: Interview-Based Validation (deepest insights)

The interview and job-graph commands are archived (`archive/README.md`); run the path by hand:

1. Practice with a colleague or a persona using the script in `interview-guide.md`.
2. Conduct real interviews with that script; save the notes in the interviews folder under `product/research`.
3. Synthesize the notes with `job-graph-template.md` into the job-graphs folder under `product/research`.
4. Create PRDs from the top priorities: `/create-prd "Help parents find age-appropriate gifts"`.

**When to use:** You need deep qualitative insights, have access to real users, or are making high-stakes product decisions.

### Option D: Combined Approach (most thorough)

```bash
# Phase 1: Quantitative signal
/segment --b2c "product" --depth=deep
/research-segment "product" "top-segment" --marketing
/generate-ads --segment=product/hypotheses/H-001_top-segment.md

# Phase 2: Qualitative depth (after campaign data)
# Run the manual interview script (interview-guide.md), then
# fill job-graph-template.md from the notes

# Phase 3: Product decisions
roadmap synthesis (general-purpose agent)
/create-prd "top priority job"
```

**When to use:** High-stakes product with time for proper research. Combines quantitative signals with qualitative depth.

## Choosing a Workflow

| Factor | Option A | Option B | Option C | Option D |
|--------|----------|----------|----------|----------|
| Time required | 2-3 weeks | 1-2 weeks | 3-4 weeks | 6-8 weeks |
| Budget needed | Ad spend ($500+) | Ad spend ($200+) | None | Ad spend + time |
| User access needed | No | No | Yes (5-8 users) | Yes (5-8 users) |
| Insight depth | Behavioral signals | Hypothesis validation | Deep qualitative | Comprehensive |
| Best for | B2C with ad channels | Quick hypothesis tests | Complex B2B decisions | New market entry |
| Risk if skipped | Building on assumptions | Untested value props | Missing user context | Gaps in understanding |

## Priority Formula

Focus on jobs with highest ROI potential:

```
Priority = (Importance x Frequency x GAP) / 5

Where:
- Importance: 1-10 (user-reported)
- Frequency: 1 (yearly) to 10 (daily)
- GAP: 10 - Satisfaction
```

Categorize the score with the AJTBD Priority thresholds in the hub (`SKILL.md` → Prioritization Matrix → Algorithm 1).

### Priority vs ODI Scoring

Use AJTBD Priority for consumer products and high-frequency jobs, ODI Opportunity for enterprise/B2B and importance-driven jobs. The ODI formula and thresholds: `ajtbd-methodology` -> Algorithm 2.

When scores diverge, investigate: a high-importance, low-frequency job (high ODI, low AJTBD) might be a high-value niche worth pursuing.

## Four Forces Analysis

Every switching decision involves four forces. Ensure your research captures all four:

```
        PUSH (away from current)          PULL (toward new)
        ────────────────────────          ──────────────────
        Pain with current solution        Attraction of new solution
        "I'm frustrated that..."          "I wish I could..."

        ↓ Forces promoting change ↓       ↓ Forces promoting change ↓


        ↑ Forces resisting change ↑       ↑ Forces resisting change ↑

        HABIT (inertia)                   ANXIETY (fear of new)
        ────────────────                  ─────────────────────
        Comfort with current solution     Fear of switching
        "I'm used to..."                  "What if it doesn't..."
```

### Research Coverage Check

For each segment, verify you've captured evidence for all four forces:

| Force | Evidence Type | Minimum Evidence |
|-------|-------------|------------------|
| Push | Specific frustrations with status quo | 3+ distinct pain points |
| Pull | Desired outcomes or features | 3+ attraction factors |
| Anxiety | Concerns about switching | 2+ fears identified |
| Habit | Current behaviors and workarounds | 2+ habits documented |

If any force has zero evidence, your research has a blind spot. Go back and investigate.

## Output Location

All AJTBD and research outputs are stored in `product/`:

```
product/
├── research/            # All research outputs
│   ├── interviews/      # AJTBD interview transcripts
│   ├── job-graphs/      # Synthesized job graphs
│   ├── personas/        # Generated/refined personas
│   ├── segments/        # /segment --b2c, --b2b outputs
│   └── *.md             # /research report outputs
├── hypotheses/          # /research-segment hypotheses + marketing
├── auto-interviews/     # Self-interview transcripts
├── campaign-results/    # Campaign validation data
├── marketing/
│   ├── copy/            # /landing-page copy outputs
│   └── campaigns/       # /generate-ads outputs (Meta + Google specs)
```

## Workflow State Transitions

```
SEGMENTS → HYPOTHESES → VALIDATION → JOB_GRAPH → ROADMAP → PRD

Each state has:
- Entry criteria (what must exist to start)
- Exit criteria (what must be produced to move on)
- Quality check (what validates the output)
```

| State | Entry Criteria | Exit Criteria | Quality Check |
|-------|---------------|---------------|---------------|
| SEGMENTS | Product description | 5 ranked segments | TAM/SAM/SOM calculated |
| HYPOTHESES | At least 1 segment | 5+ testable hypotheses per segment | Each has job statement + Four Forces |
| VALIDATION | Hypotheses exist | Campaign data OR interview transcripts | Statistical significance OR theme saturation |
| JOB_GRAPH | 5+ validated data points | Prioritized job graph | Priority scores calculated, top 3 identified |
| ROADMAP | Job graph exists | Ordered feature list with rationale | Aligned to top priority jobs |
| PRD | Roadmap item selected | Task-ready PRD | Acceptance criteria defined |

## Common Mistakes

| Mistake | Consequence | Prevention |
|---------|-------------|------------|
| Skipping segments, going straight to interviews | Interviewing wrong people | Always start with segment analysis |
| Not practicing interviews first | Poor question quality, leading questions | Rehearse the script in `interview-guide.md` before real interviews |
| Validating only Push and Pull | Missing Anxiety and Habit kills adoption | Four Forces coverage check |
| Using ODI for consumer products | Frequency matters for consumer habits | Use AJTBD Priority for B2C |
| Treating hypotheses as facts | Building on unvalidated assumptions | Require validation step before PRD |
| Too few interviews per segment | Themes don't saturate | 5-8 interviews minimum per segment |
