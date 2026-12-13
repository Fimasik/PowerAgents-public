# PowerAgents Quick Start

Which command for which situation. Architecture, worktree and verification rules: [`CLAUDE.md`](../CLAUDE.md).

---

## When to use what

### Development

| Situation | Command |
|-----------|---------|
| Prepare a new or existing project (after `/init`) | `/pa-init` (`--check` drift, `--refresh` tools) |
| Implement a feature or fix a bug | `/ship [PRD path or description]` |
| Merge a worktree branch back to main | `/merge` |
| Refine vague requirements (Socratic + bias scan, plan-mode companion) | `/think [task]` |
| Create a PRD from a feature request | `/create-prd [description]` |
| Run the PRD queue in parallel sessions | `/wave` ([runbook](wave-runbook.md)) |

**New-project path:** `/init` → `/pa-init` → `/create-prd` → `/wave start`.

**`/ship` pipeline:** plan gate → worktree → `prd-execution` contour (tests first, implement, checks) → code review → evaluator → GATE 2 → commit.  
`--quick` runs a minimal quality pass (code-review low effort + evaluator only). `--auto` skips GATE 2 on a PROCEED verdict; the plan gate always asks. `--no-worktree` works on an in-place `ship/*` branch, fast-forwarded back at the end.

---

### Verification

| Situation | Command |
|-----------|---------|
| Check if work is actually done | `/pizdej` |
| After research/analysis before presenting results | `/pizdej` with discovery lens |
| Code delivery check | `/pizdej` with delivery lens |

Rules and verdicts: `.claude/skills/verification/SKILL.md`.

---

### Research & Product

| Situation | Command |
|-----------|---------|
| Market, technical, or product research | `/research [topic]` |
| Find best customer segments | `/segment --b2c`\|`--b2b` |
| Generate segment hypotheses via web + AI personas | `/research-segment` |
| Track a hypothesis from idea to validated/killed | `/hypothesis new \| ship \| validate` |
| Watch a competitor: profile, what changed, risks | `/watch` |
| Estimate an outsourcing bid from SOW/RFP | `/estimate [doc path]` |

---

### Marketing & Content

| Situation | Command |
|-----------|---------|
| Build a landing page | `/landing-page` |
| Generate Meta/Google ad campaigns | `/generate-ads` |

---

### Utilities

| Situation | Command |
|-----------|---------|
| Learn from a pizdej run (save patterns/rules) | `/learn` |
| Convert markdown to PDF (Cyrillic-safe) | `/md-to-pdf [file]` |

---

## Architecture, worktrees, verification

See [`CLAUDE.md`](../CLAUDE.md). Archived commands: `archive/README.md`.

---

## SSOT rules

| Artifact | Single source of truth |
|----------|------------------------|
| Feature scope | `product/prd/FEATURE.md` |
| Hypothesis | `product/hypotheses/H-NNN_slug.md` |
| Skill description | Skill frontmatter `description:` (not CLAUDE.md, not README) |
| Verification logic | `.claude/skills/verification/SKILL.md` |
