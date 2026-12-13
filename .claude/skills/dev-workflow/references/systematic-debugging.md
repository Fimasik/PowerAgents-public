# Systematic Debugging

> "No fixes without root cause investigation first"

## The Iron Law: Root Cause

```
NO FIXES WITHOUT ROOT CAUSE INVESTIGATION FIRST
```

Complete Phase 1 and Phase 2 before proposing a fix — a fix without a confirmed root cause treats the symptom and usually moves the bug.

### Why This Matters

- Symptom fixes create new bugs
- Root cause fixes prevent recurrence
- Understanding WHY is more valuable than patching WHAT
- Shortcuts lead to debugging sessions, not solutions

---

## The 4-Phase Process

```
Phase 1: REPRODUCE → Phase 2: ISOLATE → Phase 3: FIX → Phase 4: VERIFY
         ↑                                                      |
         |______________________ FAILED? ______________________|
```

### Phase 1: REPRODUCE

**Goal:** Reliably trigger the bug on demand.

**Steps:**

1. **Get exact reproduction steps** from report/user
2. **Create minimal test case** that fails
3. **Document environment** (browser, OS, versions)
4. **Capture evidence** (screenshots, console logs, network)

**Output Required:**

```markdown
## Reproduction

**Steps:**
1. [exact step]
2. [exact step]
3. [exact step]

**Expected:** [what should happen]
**Actual:** [what happens instead]

**Evidence:**
- Console: [error message]
- Screenshot: [attached/path]
- Environment: [browser/OS/versions]

**Minimal test case:**
\`\`\`typescript
it('should [expected behavior]', () => {
  // This test currently FAILS, proving the bug exists
});
\`\`\`
```

**Cannot proceed to Phase 2 until:**
- [ ] Bug is reproducible on demand
- [ ] Minimal test case written and failing
- [ ] Evidence captured

---

### Phase 2: ISOLATE

**Goal:** Find the EXACT location and cause of the bug.

**Techniques:**

| Technique | When to Use |
|-----------|-------------|
| **Binary search** | Large codebase, unknown location |
| **Console logging** | Need to trace data flow |
| **Breakpoints** | Complex state interactions |
| **Git bisect** | Bug appeared after some commit |
| **Dependency isolation** | Third-party library suspected |

**Binary Search Process:**

```
1. Add log at entry point → data correct?
2. Add log at exit point → data wrong?
3. Add log at midpoint → narrow down
4. Repeat until single line identified
```

**Hypothesis Tracking Table:**

Before diving into code, form hypotheses and track them:

| # | Hypothesis | Likelihood | Evidence Needed | Verdict |
|---|------------|------------|-----------------|---------|
| 1 | [Most likely cause] | High | [What to check] | [PENDING] |
| 2 | [Second guess] | Medium | [What to check] | [PENDING] |
| 3 | [Alternative] | Low | [What to check] | [PENDING] |

**For each hypothesis, investigate:**

```markdown
### Hypothesis 1: [Name]

**Evidence For:**
- [observation supporting this hypothesis]

**Evidence Against:**
- [observation contradicting this hypothesis]

**Code Locations Checked:**
- `file:line` - [what was found]

**Logs/Errors Observed:**
\`\`\`
[relevant output]
\`\`\`

**Verdict:** CONFIRMED / RULED OUT / PARTIALLY CONFIRMED
```

**Root Cause Analysis:**

Ask "Why?" 5 times:

```
Bug: Button doesn't work
Why 1: Click handler not firing → Why?
Why 2: Event listener not attached → Why?
Why 3: Component renders before ref ready → Why?
Why 4: useEffect dependency missing → Why?
Why 5: Copy-pasted from example without understanding

ROOT CAUSE: Missing dependency in useEffect
```

**Output Required:**

```markdown
## Root Cause Analysis

**Symptom:** [what user sees]

**Location:** [file:line]

**Root cause:** [the actual bug, not symptom]

**Hypothesis Results:**
| # | Hypothesis | Verdict |
|---|------------|---------|
| 1 | [hypothesis] | CONFIRMED / RULED OUT / PARTIAL |
| 2 | [hypothesis] | CONFIRMED / RULED OUT / PARTIAL |

**Why chain:**
1. [symptom] → because
2. [intermediate cause] → because
3. [intermediate cause] → because
4. [root cause]

**Evidence:**
\`\`\`
[console output / debugger state / git bisect result]
\`\`\`
```

**Cannot proceed to Phase 3 until:**
- [ ] Exact location identified (file:line)
- [ ] Root cause understood (not just symptom)
- [ ] Hypotheses documented with verdicts
- [ ] "Why chain" documented
- [ ] Evidence supports conclusion

---

### Phase 3: FIX

**Goal:** Implement minimal, targeted fix for root cause.

**Rules:**

1. **Fix root cause, not symptom** — Address what you found in Phase 2
2. **Minimal change** — Don't refactor while fixing bugs
3. **One fix per bug** — Don't bundle unrelated changes
4. **Test proves fix** — The failing test from Phase 1 must pass

**Fix Checklist:**

- [ ] Fix addresses root cause from Phase 2
- [ ] Change is minimal (only what's necessary)
- [ ] No unrelated refactoring included
- [ ] Failing test now passes
- [ ] No new tests broken

**Output Required:**

```markdown
## Fix Applied

**Change:** [brief description]

**Files modified:**
- [file]: [what changed]

**Why this fixes it:**
[Explain connection to root cause]

**Test result:**
\`\`\`
PASS src/component.test.ts
  ✓ should [expected behavior] (15ms)
\`\`\`
```

---

### Phase 4: VERIFY

**Goal:** Confirm fix works and nothing else broke.

**Verification Checklist:**

- [ ] Original reproduction steps no longer produce bug
- [ ] All existing tests pass
- [ ] New test added to prevent regression
- [ ] Related functionality still works
- [ ] Edge cases tested

**Regression Test:**

```typescript
// Add test that would have caught this bug
describe('Regression: [bug description]', () => {
  it('should [correct behavior]', () => {
    // Arrangement that triggers the bug scenario
    // Assertion that proves fix works
  });
});
```

**Output Required:**

```markdown
## Verification Complete

**Original bug:** Fixed [PASS]
**Test suite:** All pass [PASS]
**Regression test:** Added [PASS]

**Evidence:**
\`\`\`
Test Suites: X passed, X total
Tests: Y passed, Y total
\`\`\`

**Manual verification:**
- [x] Tested reproduction steps
- [x] Bug no longer occurs
- [x] Related features work
```

---

## Integration with Other Skills

| Skill | Integration |
|-------|-------------|
| `references/dev-rules-knowledge.md` | Write the failing test that reproduces the bug before the fix |
| `verification` | Evidence Gate applies — no claims without proof |
| `references/trace-data-flow.md` | Use during Phase 2 isolation |

## When to Escalate

- Cannot reproduce after 30 minutes → Ask for more details
- Root cause unclear after investigation → Pair with colleague
- Fix requires breaking changes → Get approval first
- Multiple potential causes → Document all, discuss approach

---

## Quick Reference

```
REPRODUCE → ISOLATE → FIX → VERIFY
    ↓           ↓        ↓       ↓
  Test       Why?x5   Minimal  Evidence
  case       chain     fix     output
```

**Minimum required for each phase:**

| Phase | Minimum |
|-------|---------|
| Reproduce | Failing test + steps + evidence |
| Isolate | File:line + why chain + evidence |
| Fix | Minimal change + test passes |
| Verify | All tests + regression test + manual check |
