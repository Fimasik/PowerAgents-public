# Summary Report Templates

Standardized output templates for task completion, verification, and pizdej reports. These templates ensure consistent structure across PowerAgents workflows. Field shapes for
verification output are owned by the `verification` skill, not duplicated here.

## Template Selection

| Situation | Template | Typical Length |
|-----------|----------|---------------|
| Complex task completion (4+ files, architectural) | Full Summary | Long |
| Simple task completion (1-3 files, isolated) | Quick Summary | Short |
| `/pizdej` output | Verification & Pizdej Report | Medium |
| TRIVIAL task (docs/config, <20 lines) | Trivial Check | 3 lines |

---

## Full Summary Template

For complex features, multi-file changes, and handoff-worthy deliverables.

```markdown
# Task Completed: [Task Title]

**Completed**: YYYY-MM-DD HH:MM
**Task Source**: [PRD path, task description, or link]
**Complexity**: [TRIVIAL / SIMPLE / MODERATE / COMPLEX]

---

## Summary

[2-3 sentences describing what was accomplished and the approach taken]

---

## What Was Done

### Implementation

1. [Major change 1]
2. [Major change 2]
3. [Major change 3]

### Key Decisions

| Decision | Rationale | Alternatives Considered |
|----------|-----------|------------------------|
| [Decision 1] | [Why chosen] | [What else was evaluated] |
| [Decision 2] | [Why chosen] | [What else was evaluated] |

---

## Changes Made

| File | Change Type | Description |
|------|-------------|-------------|
| `path/to/file1` | Modified | [What changed] |
| `path/to/file2` | Created | [What it does] |
| `path/to/file3` | Deleted | [Why removed] |

---

## Testing & Verification

### Build Status

| Check | Status | Evidence |
|-------|--------|----------|
| Build passes | [PASS/FAIL] | [Command output or "N/A for non-code"] |
| Tests pass | [PASS/FAIL] | [Test output summary] |
| Linter clean | [PASS/FAIL] | [Lint output] |
| Type check | [PASS/FAIL] | [TypeScript output] |

### Manual Verification

- [x] [Verified item 1] — [evidence]
- [x] [Verified item 2] — [evidence]
- [ ] [Unverified item] — [reason / plan to verify]

### Coverage (if applicable)

- New code coverage: [X]%
- Overall coverage: [Y]%

---

## Quality Assessment

### Findings

| Severity | Finding | Evidence | Fix |
|----------|---------|----------|-----|
| [high/medium] | [what is wrong] | [`file:line` — no echoed content] | [concrete action] |

Findings only — checks that passed collapse into one line. Polish goes in a
single Nits list, not its own row.

### Confidence

**Confidence: [before]% → [after]%** — [calibration reason]

---

## Gaps & Follow-ups

### Gaps, worst first

1. **High** — would break production or invalidate the analysis: [list or "None"]
2. **Medium** — degrades quality: [list or "None"]
3. **Nits** — polish, one clause each: [list or "None"]

### Known Issues

- [ ] [Issue] — [priority, blocking status]

### Technical Debt

- [Debt item introduced, if any]

### Future Improvements

- [Enhancement discovered during implementation]

---

## Related

- **Task File**: `product/prd/XXX_task-name.md`
- **Verification Report**: `product/review/YYYY-MM-DD_[slug]-verification.md`
- **PR**: [Link if created]
```

---

## Quick Summary Template

For bug fixes, single-file changes, refactoring, and documentation updates.

```markdown
# Completed: [Task Title]

**Date**: YYYY-MM-DD
**Complexity**: [TRIVIAL / SIMPLE]

## Done
- [What was accomplished]

## Changes
| File | Change |
|------|--------|
| `file` | [What changed] |

## Verified
- [How it was tested, with evidence]

## Notes
- [Important notes, known limitations, or follow-ups]
```

---

## Verification & Pizdej Report Template

Output format for `/pizdej`. Saved to
`product/review/YYYY-MM-DD_[subject-slug]-pizdej.md`.

**This file does not define the shape.** The evaluator returns JSON per the
Evaluator Output Contract in the `verification` skill, which is the single
source of truth for the fields; duplicating them here is how the two drift
apart. Read that contract, then render it.

Rendering rules — the parts that are about the document, not the data:

- Findings only. Passed checks collapse into the contract's one `passed` line;
  never a table of OKs.
- No echo. Reference `file:line`; never quote file contents or diffs into the
  report.
- Carry `nits` across as one short list. They are cheap to keep and
  unfalsifiable once dropped.
- State which row of **When to Stop Re-Verifying** ended the loop, and whether
  the final state was reviewed or only checked mechanically.
- One file per run. Chat gets a verdict plus the path, nothing more.
- Group findings by severity, worst first, each with its evidence and its fix.
  Where a finding carries `origin`, say it — a defect the last patch created
  reads differently from one that was there all along.

---


## Trivial Check Template

For TRIVIAL complexity tasks (1 file, <20 lines, docs/config only). No agent, no saved
report — the inline check's verdict goes straight to chat.

```markdown
## Verification: [Topic]
**Complexity:** TRIVIAL
**Quick check:** [PASS/FAIL] Syntax valid, [PASS/FAIL] No secrets, [PASS/FAIL] Follows conventions
**Status:** [READY / NOT READY]
```

---

## Placeholder Field Reference

All placeholder fields used across templates, with expected values:

| Placeholder | Expected Value | Used In |
|-------------|---------------|---------|
| `[Task Title]` / `[Subject]` | Descriptive name of work | All templates |
| `YYYY-MM-DD` | ISO date (e.g., 2026-03-06) | All templates |
| `[TRIVIAL/SIMPLE/MODERATE/COMPLEX]` | Complexity from phase 0 detection | All templates |
| `[high/medium]` | Severity per the `verification` skill's definitions | Findings tables |
| `[pre-existing/fix-introduced]` | Finding `origin`, from round 2 onward | Findings tables |
| `[PASS/FAIL]` | Binary check result | Build/test status tables |
| `[MET/NOT MET/PARTIAL]` | Requirement fulfillment status | Task alignment |
| `Fact/Inference/Assumption` | Claim grounding type | Grounding tables |
| `[PROCEED/FIX/BLOCKED]` | Pizdej verdict | Pizdej reports |
| `[before]% → [after]%` | Pre/post calibration confidence | Confidence lines |
| `[subject-slug]` | Kebab-case subject for filenames | File paths |

---

## File Naming Conventions

| Report Type | Filename Pattern | Save Location |
|-------------|-----------------|---------------|
| Verification / Pizdej | `YYYY-MM-DD_[subject-slug]-pizdej.md` | `product/review/` |
| Challenge | `YYYY-MM-DD_[subject-slug]-challenge.md` | `product/review/` |
| Trade-off | `YYYY-MM-DD_[subject-slug]-tradeoff.md` | `product/review/` |

---

## Usage Guidelines

### When to Use Full Summary

- Complex features with 4+ files changed
- Architectural decisions made
- Work that will be handed off to another person or agent
- Tasks with deployment or migration steps

### When to Use Quick Summary

- Bug fixes (isolated, 1-3 files)
- Single-file refactoring
- Documentation updates
- Config changes

### Checklist Before Submitting Any Report

- [ ] All acceptance criteria addressed (or gaps documented)
- [ ] Evidence provided for all claims (no "should work")
- [ ] Findings carry evidence and a concrete fix; nits kept as one list
- [ ] Which row of "When to Stop Re-Verifying" ended the loop is stated
- [ ] Confidence calibrated with penalties applied
- [ ] Follow-ups and known issues captured
- [ ] Report saved to `product/review/` with correct filename
