---
description: Socratic task refinement before execution - auto-research the question, surface assumptions and cognitive biases, ask only the questions that change what gets built, output a refined spec
disable-model-invocation: true
allowed-tools: Agent, Task, Skill, Read, Write, Glob, Grep, WebSearch, WebFetch, AskUserQuestion, TodoWrite
argument-hint: [task, feature, or decision to refine] [--quick]
---

# Think

Socratic refinement of WHAT to build and WHY — before any planning of HOW.
Complements plan mode, never replaces it: plan mode explores implementation;
`/think` interrogates requirements. Run it inside plan mode when both apply.

**PLANNING ONLY.** No code, no file edits — the only Write is the refined
spec into `product/think/`. If asked to implement: "/think refines,
/create-prd formalizes, /ship builds."

## Step 1: Classify

From `$ARGUMENTS`: type (feature / bugfix / refactor / decision / idea-to-test)
and complexity. `--quick` → skip Step 2, single question round.

If the input is an untested business idea (the unknown is "will users/the
market respond?", not "what exactly do we build?") → say so and route to
`/hypothesis new` — the falsifiability gate lives there, STOP.

## Step 2: Research First (never ask what you can look up)

Dispatch ONE `Explore` agent (read-only): constraints, prior art in the
codebase, similar existing solutions, affected components — compact
structured findings with `file:line` refs, not prose. Add WebSearch only when
the question hinges on external facts. A question research can answer is
NEVER asked to the user.

## Step 3: Bias Scan

Load the `cognitive-bias-detector` skill. From the request + findings, name
the 2–4 biases that threaten THIS task (confirmation bias, anchoring on the
first solution, planning fallacy, sunk cost, shiny-object...). Every detected
bias must surface as either a Socratic question (Step 4) or an explicit risk
in the spec (Step 5) — a named bias with no consequence is noise.

## Step 4: Socratic Rounds (max 2 rounds × ≤4 questions)

Use AskUserQuestion with concrete options. HARD FILTER — a question is asked
only if ALL three hold:

1. The answer changes what gets built (decision-changing test);
2. Step 2 research could not answer it;
3. It is grounded in a specific finding or detected bias — no generic
   checklist questions.

Priority order: intent (the job behind the request) → success (how we will
know it worked) → scope boundary (what is explicitly out) → bias-driven
challenge ("what would make this the wrong thing to build?"). Paraphrase
answers back in one line each; stop early once nothing decision-changing
remains.

## Step 5: Refined Spec (write once)

Adequacy self-check first (binary, no scores): does it solve the stated
problem? is there a 10x simpler alternative for 80% of the value? is every
detected bias addressed? Any CONCERN → one more question round, then escalate.

Save to `product/think/YYYY-MM-DD_[task-slug].md`:

```markdown
# Refined: [task]
## Goal (the job, not the feature)
## Non-goals (explicitly out of scope)
## Constraints (from research, file:line refs)
## Decisions (question → answer, one line each)
## Risks & Biases (detected → how addressed)
## Recommended Next Step
```

Chat gets ≤5 lines — goal, decision count, top risk, spec path, handoff:

| Refined into | Next command |
|--------------|--------------|
| Feature/fix to build | `/create-prd product/think/[spec].md` |
| Untested business idea | `/hypothesis new "[statement]"` |
| Pure decision | done — the spec IS the record |

## When NOT to Use

- Requirements already clear → `/create-prd` directly
- Only implementation is ambiguous → plan mode alone
- Untested business idea → `/hypothesis new`
