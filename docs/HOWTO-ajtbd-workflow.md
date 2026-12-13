# HOWTO: AJTBD Interview & Job Graph Workflow

A complete guide to using the AJTBD (Advanced Jobs-to-be-Done) system in PowerAgents.

> **Archived (2026-12):** `/interview`, `/job-graph` and their agents are not active. The
> commands below work only after restoring them — see [archive/README.md](../archive/README.md).
> The `ajtbd-methodology` skill (interview scripts, job-graph templates) stays available.

## Table of Contents

1. [Quick Start](#quick-start)
2. [Understanding the System](#understanding-the-system)
3. [Workflow 1: Practice Interviews](#workflow-1-practice-interviews)
4. [Workflow 2: Real User Interviews](#workflow-2-real-user-interviews)
5. [Workflow 3: Job Graph Synthesis](#workflow-3-job-graph-synthesis)
6. [Complete Pipeline Example](#complete-pipeline-example)
7. [Skill Levels & Progression](#skill-levels--progression)
8. [Troubleshooting](#troubleshooting)
9. [Best Practices](#best-practices)

---

## Quick Start

### 5-Minute Demo: Practice Your First Interview

```bash
# 1. Start a practice session with an easy persona
/simulate-user "busy parent looking for gift ideas" --difficulty=easy

# 2. Interview the persona (ask questions, probe deeper)
# Say "feedback" when done to get assessment

# 3. Review your score and try again with medium difficulty
/simulate-user "busy parent looking for gift ideas" --difficulty=medium
```

### Your First Job Graph

```bash
# After conducting interviews, synthesize insights
/job-graph "gift givers"

# Or from existing interview files
/job-graph --from-file product/research/<product>/interviews/
```

---

## Understanding the System

### Components Overview

| Component | Purpose | When to Use |
|-----------|---------|-------------|
| `/interview` | Conduct real user interviews | With actual users |
| `/simulate-user` | Practice with AI personas | Before real interviews |
| `/job-graph` | Synthesize interview data | After 3+ interviews |

### Data Flow

```
Practice          Real Interviews       Analysis
────────         ───────────────       ────────
/simulate-user → /interview → transcripts → /job-graph → priorities
     ↓                ↓                          ↓
  feedback        job cards               recommendations
```

### Storage Structure

All data is project-based:

```
product/research/
└── [ProjectName]/           # Based on where you run commands
    ├── interviews/          # Raw transcripts
    │   └── YYYY-MM-DD_[segment]_[id].md
    ├── job-graphs/          # Synthesized analysis
    │   └── YYYY-MM-DD_[segment].md
    └── personas/            # Saved personas for reuse
        └── [segment]_[archetype].md
```

---

## Workflow 1: Practice Interviews

### Purpose

Build interviewing skills before talking to real users. The AI simulates realistic interview subjects with varying difficulty levels.

### Step-by-Step

#### 1. Choose Your Segment

Think about who you want to interview:
- "Young professionals managing personal finances"
- "Parents buying gifts for children"
- "Small business owners tracking expenses"

#### 2. Start Easy (Recommended for Beginners)

```bash
/simulate-user "young professionals budgeting" --difficulty=easy
```

**Easy mode characteristics:**
- Persona gives reasonably complete answers
- Minimal tangents or confusion
- 1-2 probes needed for depth
- Good for learning question flow

#### 3. Progress to Medium

```bash
/simulate-user "young professionals budgeting" --difficulty=medium
```

**Medium mode characteristics:**
- Some vague initial answers
- Occasional tangents
- 2-3 probes needed for depth
- Balances challenge with learning

#### 4. Challenge Yourself with Hard

```bash
/simulate-user "young professionals budgeting" --difficulty=hard
```

**Hard mode characteristics:**
- Maximum realism (vague, contradictory, emotional)
- Frequent tangents and deflection
- 3-4 probes needed for depth
- Simulates difficult real interviews

#### 5. Try Different Archetypes

```bash
# Time-poor, gives short answers
/simulate-user "busy executives" --archetype=overwhelmed

# Data-focused, challenges your questions
/simulate-user "engineers" --archetype=analytical

# Talks too much, goes on tangents
/simulate-user "enthusiastic users" --archetype=enthusiastic

# Guarded, tests your rapport-building
/simulate-user "skeptical veterans" --archetype=skeptical
```

#### 6. Get Feedback

Say "feedback" or "end session" to exit roleplay and receive:
- Overall score (1-10)
- What worked well
- Missed opportunities
- Hidden insights you didn't uncover
- Specific improvement recommendations

### Practice Progression Path

```
Week 1: Easy mode, focus on question flow
        ↓
Week 2: Medium mode, practice probing
        ↓
Week 3: Hard mode with different archetypes
        ↓
Week 4: Ready for real interviews!
```

---

## Workflow 2: Real User Interviews

### Purpose

Conduct structured AJTBD interviews with actual users, with AI assistance for documentation and probing suggestions.

### Before the Interview

#### 1. Prepare Your Hypothesis

```bash
/interview "budgeting app" "young professionals"
```

The system will ask for:
- **Job Hypothesis**: What you think their main job is
- **Solution Hypothesis**: What they currently use
- **Research Goal**: What decision this informs
- **Qualifying Criteria**: How to verify they're the right segment

#### 2. Set Up Recording (Optional)

If recording the interview (with permission):
- Audio recording for transcript
- Notes for key quotes

### During the Interview

#### Interview Flow (60 minutes)

| Phase | Time | Your Focus |
|-------|------|------------|
| Introduction | 3 min | Build rapport, explain purpose |
| Qualifying | 10 min | Verify segment fit |
| Navigation | 5 min | Find the main job to explore |
| Deep Examination | 35 min | Extract all job elements |
| Closing | 5 min | Final insights, thank participant |

#### AI Assistance

The interviewer agent behind `/interview` (archived — restore per [archive/README.md](../archive/README.md)) will:
- Prompt you with the next question area
- Suggest probing questions when responses are shallow
- Document responses in structured format
- Track which job elements you've captured

#### Key Questions to Ask

**For Expected Result:**
> "What result do you usually get when you [do this]?"

**For Context:**
> "What situation are you in when this happens?"

**For Trigger:**
> "What typically starts you doing this?"

**For Higher-Level Job:**
> "After you get [result], what does that help you do?"

**For Emotions:**
> "How do you want to feel when this works well?"
> "Do you feel any negative emotions around this?"

**For Importance (1-10):**
> "How important is this to you, where 10 is life-or-death?"

**For Satisfaction (1-10):**
> "How satisfied are you with your current approach?"

**For Problems:**
> "What problems have you had getting [result]?"

### After the Interview

#### 1. Review the Job Card

The system creates a structured job card:

```markdown
## Job Card: Track Spending Patterns

### Expected Result
Know where my money goes each month

### Solution
Bank app + spreadsheet

### Context
End of month, after bills are paid

### Trigger
Seeing account balance lower than expected

### Higher-Level Job
Feel financially secure and avoid arguments with partner

### Emotions
- Positive: Peace of mind, control
- Negative: Anxiety, guilt

### Metrics
- Importance: 8/10
- Satisfaction: 5/10
- GAP: 3 (HIGH OPPORTUNITY)

### Problems
1. Bank categories don't match my mental model
2. Takes too long to reconcile
3. Partner and I categorize differently
```

#### 2. Save and Continue

```bash
# Interview saved automatically to:
# product/research/[Project]/interviews/YYYY-MM-DD_[segment]_001.md

# Conduct more interviews (aim for 5-8 per segment)
/interview "budgeting app" "young professionals"
```

---

## Workflow 3: Job Graph Synthesis

### Purpose

Combine insights from multiple interviews into prioritized job graphs that inform product decisions.

### Prerequisites

- At least 3 interviews with the same segment
- Interviews saved in `product/research/[Project]/interviews/`

### Step-by-Step

#### 1. Run Job Graph Synthesis

```bash
# From all interviews for a segment
/job-graph "young professionals"

# From specific files
/job-graph --from-file product/research/BudgetApp/interviews/2024-*.md

# Visualization only
/job-graph --visualize "young professionals"

# Priority analysis only
/job-graph --priorities "young professionals"
```

#### 2. Review the Visual Graph

The system generates a Mermaid diagram:

```mermaid
graph TD
    classDef critical fill:#ff6b6b,stroke:#c92a2a,color:#fff
    classDef high fill:#ffd43b,stroke:#fab005,color:#000
    classDef medium fill:#69db7c,stroke:#37b24d,color:#000

    H1[Feel financially secure]

    J1[[Track spending: Priority 72]]:::critical
    J2[[Plan for goals: Priority 45]]:::high
    J3[[Share with partner: Priority 28]]:::medium

    H1 --> J1
    H1 --> J2
    J1 --> J3
```

#### 3. Understand the Priority Matrix

| Rank | Job | Priority | Action |
|------|-----|----------|--------|
| 1 | Track spending patterns | 72 | **CRITICAL** - Focus here |
| 2 | Plan for financial goals | 45 | HIGH - Roadmap |
| 3 | Share finances with partner | 28 | MEDIUM - Backlog |

**Priority Formula:**
```
Priority = (Importance × Frequency × GAP) / 100

Where:
- GAP = 10 - Satisfaction
- Higher GAP = bigger opportunity
```

#### 4. Review Four Forces Analysis

For top priority jobs, understand behavioral forces:

| Force | Level | Evidence |
|-------|-------|----------|
| **Push** (pain with current) | HIGH | "I hate not knowing where money went" |
| **Pull** (attraction to new) | HIGH | "I want that dashboard overview feeling" |
| **Anxiety** (fear of change) | MEDIUM | "What if I set it up wrong?" |
| **Habit** (inertia) | LOW | "My spreadsheet is annoying anyway" |

**Switch Likelihood:** HIGH — Strong push/pull, manageable anxiety, low habit barrier.

#### 5. Take Action

```bash
# Create development task from top job
/create-prd "Automated spending categorization for Track Spending job"

# Challenge the recommendations
/challenge "Job graph priority recommendations"

# Research specific opportunity
/research --type=product "spending categorization solutions"
```

---

## Complete Pipeline Example

### Scenario: Building a Gift-Giving App

#### Week 1: Practice

```bash
# Day 1-2: Learn the flow
/simulate-user "parents buying gifts for kids" --difficulty=easy
/simulate-user "parents buying gifts for kids" --difficulty=easy

# Day 3-4: Build probing skills
/simulate-user "parents buying gifts for kids" --difficulty=medium
/simulate-user "grandparents gifting" --difficulty=medium

# Day 5: Challenge yourself
/simulate-user "last-minute gift buyers" --difficulty=hard --archetype=overwhelmed
```

#### Week 2: Real Interviews

```bash
# Conduct 5-8 interviews
/interview "gift giving app" "parents with young children"
/interview "gift giving app" "parents with young children"
/interview "gift giving app" "parents with young children"
# ... continue until saturation
```

#### Week 3: Synthesis

```bash
# Generate job graph
/job-graph "parents with young children"

# Review and challenge
/challenge "gift giving job graph recommendations"

# Create tasks for top jobs
/create-prd "Gift idea discovery for parents"
```

#### Week 4: Iterate

```bash
# Interview different segment
/interview "gift giving app" "grandparents"

# Compare segments
/job-graph --compare "parents" "grandparents"
```

---

## Skill Levels & Progression

### Beginner (Weeks 1-2)

**Focus:** Question flow and basic probing

| Do | Don't |
|----|-------|
| Use easy difficulty | Jump to hard mode |
| Follow the script | Improvise too much |
| Ask "why?" twice | Accept first answer |
| Practice 3x before real interview | Interview users unprepared |

**Success Metric:** Complete a practice session with 6/10 score

### Intermediate (Weeks 3-4)

**Focus:** Emotional depth and job elements

| Do | Don't |
|----|-------|
| Use medium difficulty | Stay in easy mode |
| Probe emotional responses | Skip feelings questions |
| Capture all 10 job elements | Stop at surface level |
| Notice contradictions | Ignore inconsistencies |

**Success Metric:** Uncover hidden insights in practice, 7/10 score

### Advanced (Weeks 5+)

**Focus:** Rapport building and difficult subjects

| Do | Don't |
|----|-------|
| Use hard mode + archetypes | Avoid challenging personas |
| Handle resistance gracefully | Get frustrated |
| Navigate tangents back to topic | Let interview derail |
| Build real rapport | Stay robotic |

**Success Metric:** 8+/10 on hard mode with skeptical archetype

---

## Troubleshooting

### Command Issues

#### "No interview data found"

```bash
# Check your data directory
ls product/research/[ProjectName]/interviews/

# Specify path explicitly
/job-graph --from-file path/to/interviews/

# Or provide data manually when prompted
```

#### "Skills not loading"

Skills auto-load based on context. If needed, explicitly reference:

```bash
# The command loads skills automatically
# If issues persist, check .claude/skills/ directory exists
```

#### "Agent not responding correctly"

```bash
# Restart the session
# Or specify different model
# Check that agent file exists in .claude/agents/research/
```

### Practice Issues

#### "Persona breaks character"

This is more likely at hard difficulty. Try:
- Use medium difficulty
- Keep questions focused
- Avoid meta-questions about the simulation

#### "Feedback seems inconsistent"

Feedback quality depends on session length. For better feedback:
- Complete at least 10 exchanges
- Cover multiple job elements
- End with "feedback" not abrupt stop

### Analysis Issues

#### "Priority scores seem wrong"

Check input data:
- Importance scores present (1-10)?
- Satisfaction scores present (1-10)?
- Frequency mentioned?

Manual adjustment:
```bash
# Focus on priorities only
/job-graph --priorities "segment"
```

#### "Mermaid diagram doesn't render"

Try in a Mermaid-compatible viewer:
- GitHub markdown preview
- Mermaid Live Editor (mermaid.live)
- VS Code with Mermaid extension

---

## Best Practices

### For Practice Sessions

1. **Start easy, progress gradually** — Build confidence before challenge
2. **Practice different archetypes** — Real users vary widely
3. **Review feedback carefully** — It highlights specific improvements
4. **Time yourself** — Real interviews have time pressure
5. **Practice probing, not just asking** — Depth matters more than coverage

### For Real Interviews

1. **Prepare your hypothesis** — Know what you're looking for
2. **Qualify early** — Don't waste time on wrong segment
3. **Follow emotional signals** — Dig into feelings
4. **Capture exact quotes** — They're gold for insights
5. **Don't lead the witness** — Ask open questions

### For Job Graphs

1. **Wait for saturation** — 5-8 interviews minimum
2. **Trust the priority math** — Don't cherry-pick favorites
3. **Challenge your conclusions** — Use `/challenge`
4. **Focus on top 3 jobs** — Don't try to solve everything
5. **Revisit after more data** — Graphs evolve

### For the Complete Workflow

```
Practice → Interview → Synthesize → Challenge → Act
    ↑                                              ↓
    └──────────── Learn & Iterate ←────────────────┘
```

---

## Quick Reference Card

### Commands

| Command | Purpose | Key Flags |
|---------|---------|-----------|
| `/simulate-user [segment]` | Practice interviews | `--difficulty=` `--archetype=` |
| `/interview [product] [segment]` | Real interviews | `--practice` `--quick` |
| `/job-graph [segment]` | Synthesize data | `--from-file` `--visualize` `--priorities` |

### Difficulty Levels

| Level | Use When | Characteristics |
|-------|----------|-----------------|
| `easy` | Learning flow | Complete answers, minimal resistance |
| `medium` | Building skills | Some vagueness, occasional tangents |
| `hard` | Advanced practice | Maximum realism, contradictions, emotions |

### Archetypes

| Type | Behavior | Challenge |
|------|----------|-----------|
| `overwhelmed` | Time-poor, short answers | Building rapport quickly |
| `analytical` | Data-focused, challenges you | Accessing emotions |
| `enthusiastic` | Verbose, tangential | Staying on track |
| `skeptical` | Guarded, tests you | Earning trust |

### Job Elements Checklist

- [ ] Expected Result
- [ ] Solution (current)
- [ ] Context
- [ ] Trigger
- [ ] Higher-Level Job
- [ ] Positive Emotion
- [ ] Negative Emotion
- [ ] Importance (1-10)
- [ ] Satisfaction (1-10)
- [ ] Problems

### Priority Thresholds

| Score | Category | Action |
|-------|----------|--------|
| > 50 | CRITICAL | Immediate focus |
| 30-50 | HIGH | Include in roadmap |
| 15-30 | MEDIUM | Consider for backlog |
| < 15 | LOW | Deprioritize |

---

## Next Steps

1. **Try it now:** `/simulate-user "your target segment" --difficulty=easy`
2. **Build skills:** Progress through difficulty levels
3. **Go real:** `/interview "your product" "your segment"`
4. **Synthesize:** `/job-graph "your segment"`
5. **Act:** `/create-prd` from top priority jobs

Happy interviewing!
