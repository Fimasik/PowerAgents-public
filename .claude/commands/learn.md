---
description: Learn from verification results - save successes, prevent failures, evolve methodology
disable-model-invocation: true
allowed-tools: Agent, Skill, Task, Read, Write, Edit, Glob, Grep
argument-hint: [verification result - "success", "failure", or file path to verification report]
---

# Learn Workflow

Continuous improvement through systematic learning from successes and failures.

## Purpose

Close the feedback loop after `/pizdej`:
- **Success** → Extract and preserve winning patterns
- **Failure** → Analyze root cause, create prevention rules
- **Always** → Propose methodology updates (manual gate), evolve the system

## Philosophy

> "A system that doesn't learn is a system that decays."

Transform one-time outcomes into permanent improvements:
```
/pizdej → [result] → /learn → [artifact] → [proposed methodology diff] → user approves → [updated methodology]
```

## Workflow

### Step 1: Parse Input

Determine learning context:

| Input | Action |
|-------|--------|
| `success` | Learn from most recent successful work |
| `failure` | Analyze most recent failure/issues |
| File path | Learn from specific verification report |
| `this` | Learn from current conversation context |

### Step 2: Gather Context

Collect:
- What was done (task/feature/research)
- Verification result (PROCEED/FIX/BLOCKED + findings)
- Outcome (expected vs. actual)

### Step 3: Extract inline

Execute extraction inline using the `lessons-learned` skill (no subagent needed):

**For Success:**
```
Extract lessons from this success:

**Task:** [what was completed]

**Outcome:** [PROCEED / FIX / BLOCKED + summary]

**Key findings:** [what went right]

**Context:** [relevant background]

Execute success learning from your instructions.
Extract reproducible patterns, assess reusability, create artifacts, update methodology.
```

**For Failure:**
```
Extract lessons from this failure:

**Task:** [what was attempted]

**Issues found:** [gaps/errors from verification]

**Context:** [relevant background]

Execute failure learning from your instructions.
Apply 5 Whys, identify root cause, create prevention rules, update methodology.
```

Agent handles:
- Pattern extraction (for successes)
- Root cause analysis via 5 Whys (for failures)
- Artifact creation (patterns/ or rules/)
- Methodology update PROPOSALS (see Step 4.5 — never auto-applied)
- INDEX.md and guidelines-changelog.md updates

### Step 4: Validate Learning (Optional)

For patterns, delegate validation to `evaluator` (discovery lens):
```
Validate this success pattern (discovery lens):

[Pattern description]

Is this actually reproducible?
What conditions made it work?
When would this fail?
```

### Step 4.5: Propose Skill Diff (manual gate)

If the lesson warrants a methodology change, render a concrete diff proposal
INSIDE the lesson artifact — a `## Proposed skill diff` section with target
file and exact old → new text. **Never edit `.claude/` (skills, agents,
commands) from /learn without explicit user approval** — a self-improvement
loop without an external quality signal drifts. Lesson bookkeeping
(`product/lessons/`, INDEX.md, guidelines-changelog.md) is applied directly;
methodology changes end the chat turn as a proposal + question, not an edit.

### Step 5: Present Results

Show user:
- What was learned (1-2 sentence summary)
- Artifacts created (type, name, purpose)
- Proposed skill diffs awaiting approval (if any)
- System evolution (before/after)
- Follow-up actions (if any)

## Artifact Types

| Type | Location | Purpose |
|------|----------|---------|
| **Success Patterns** | `product/lessons/patterns/` | Reproducible approaches |
| **Prevention Rules** | `product/lessons/rules/` | Checks to prevent issues |
| **Post-Mortems** | `product/lessons/post-mortems/` | Detailed failure analyses |

## Usage Examples

```bash
# After successful verification
/learn success

# After finding issues
/learn failure

# Learn from specific report
/learn product/review/2025-12-24-feature-x-verification.md

# Learn from current conversation
/learn this
```

## When to Use

- **After every `/pizdej`** — close the feedback loop
- **After project completion** — retrospective learning
- **When patterns emerge** — proactive extraction
- **After production issues** — post-mortem learning
