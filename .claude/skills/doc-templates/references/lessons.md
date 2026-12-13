# Lessons Templates

Full templates for creating learning artifacts. Load only when creating documents, not for general knowledge.

## Success Pattern Template

```markdown
---
name: [pattern-kebab-case]
type: success-pattern
discovered: [YYYY-MM-DD]
context: [task type where discovered]
reusability: [high/medium/low]
confidence: [high/medium/low]
---

# Pattern: [Descriptive Name]

## Summary
[One sentence description of the pattern]

## When to Apply

**Trigger Conditions**:
- Task type: [specific or general]
- Context: [when this is relevant]
- Signs: [indicators this pattern applies]

**Contra-indications**:
- [When NOT to use this pattern]

## The Pattern

### Steps
1. [Step 1]
2. [Step 2]
3. [Step 3]

### Template (if applicable)
```
[Reusable template or code snippet]
```

## Why It Works

**Mechanism**:
[Explanation of why this approach is effective]

**Evidence**:
- [Specific outcome from discovery instance]
- [Supporting data or observation]

## Examples

### Discovery Instance
- **Date**: [YYYY-MM-DD]
- **Task**: [What was being done]
- **Application**: [How pattern was used]
- **Result**: [Outcome]

## Integration Recommendations

| Location | Integration |
|----------|-------------|
| Skill | [Which skill should reference this] |
| Checklist | [Which checklist should include this] |
| Agent | [Which agent should apply this] |

## Proposed Skill Diff (optional — manual gate)

> Changes to `.claude/` are proposals only — never auto-apply; user approves first.

**Target**: `[.claude/path/to/file.md]`

Old:
```
[exact current text]
```

New:
```
[exact replacement text]
```

## Related Patterns
- [Other pattern names if related]

## Changelog
- [Date]: Created from [task context]
```

## Prevention Rule Template

```markdown
---
name: [rule-kebab-case]
type: prevention-rule
discovered: [YYYY-MM-DD]
root-cause: [brief]
severity: critical | high | medium | low
applies-to: all | [specific task types]
---

# Rule: [Descriptive Name]

## Problem This Prevents

**Issue**: [What goes wrong without this rule]

**Impact**: [Consequences of the issue]

**Frequency**: [How often this occurred before the rule]

## Root Cause

[Brief 5 Whys summary or explanation]

## The Check

### Pre-conditions
- [ ] [Condition that must be true before applying check]

### Verification Steps
- [ ] [Specific check 1]
- [ ] [Specific check 2]
- [ ] [Specific check 3]

### Failure Response
If check fails:
1. [Action 1]
2. [Action 2]

## When to Apply

| Stage | Apply? | Notes |
|-------|--------|-------|
| Planning | Y/N | [When in planning] |
| Development | Y/N | [When in development] |
| Testing | Y/N | [When in testing] |
| Review | Y/N | [When in review] |

**Task Types**:
- [x] [Task type 1]
- [x] [Task type 2]
- [ ] [Task type NOT applicable]

## Rationale

**Why This Works**:
[Explanation of prevention mechanism]

**Alternative Approaches Considered**:
- [Alternative 1]: [Why rejected]
- [Alternative 2]: [Why rejected]

## Integration

### Current Integration
| Location | Status | Details |
|----------|--------|---------|
| [Skill/Agent] | done/pending | [How integrated] |

### Recommended Integration
- [ ] Add to `[skill-name]` skill in section [X]
- [ ] Add to `[agent-name]` agent in phase [Y]
- [ ] Add to Quality Gate [Z] as criterion

## Proposed Skill Diff (optional — manual gate)

> Changes to `.claude/` are proposals only — never auto-apply; user approves first.

**Target**: `[.claude/path/to/file.md]`

Old:
```
[exact current text]
```

New:
```
[exact replacement text]
```

## History

### Discovery
- **Date**: [YYYY-MM-DD]
- **Task**: [What was being done]
- **Issue**: [What went wrong]
- **Impact**: [Consequence]

### Updates
- [Date]: [Update description]

## Related Rules
- [Other rule names if related]

## Effectiveness Tracking
| Date | Task | Applied? | Prevented Issue? |
|------|------|----------|------------------|
| | | | |
```

## Post-Mortem Template

```markdown
---
title: Post-Mortem: [Incident Name]
date: [YYYY-MM-DD]
severity: critical | high | medium
status: resolved | ongoing | monitoring
---

# Post-Mortem: [Incident Name]

## Executive Summary

**What happened**: [One sentence]
**Impact**: [Scope and severity]
**Root cause**: [One sentence]
**Resolution**: [One sentence]

## Timeline

| Time | Event |
|------|-------|
| [Time] | [What happened] |
| [Time] | [Detection] |
| [Time] | [Response] |
| [Time] | [Resolution] |

## Impact Assessment

**Scope**: [What was affected]
**Severity**: [Critical/High/Medium/Low]
**Duration**: [How long]
**Users/Tasks Affected**: [Count/Description]

## Root Cause Analysis

### 5 Whys

1. Why did [problem] occur? → [First-level cause]
2. Why did [first-level cause] happen? → [Second-level cause]
3. Why did [second-level cause] happen? → [Third-level cause]
4. Why did [third-level cause] happen? → [Fourth-level cause]
5. Why did [fourth-level cause] happen? → [Root cause]

### Contributing Factors
1. [Factor 1]
2. [Factor 2]
3. [Factor 3]

### Systemic Issues
- [Underlying system weakness 1]
- [Underlying system weakness 2]

## Resolution

### Immediate Actions Taken
1. [Action 1]
2. [Action 2]

### Verification
- [How we verified the fix]

## Prevention

### Short-term (Immediate)
- [ ] [Action 1]
- [ ] [Action 2]

### Medium-term (This Week)
- [ ] [Action 1]
- [ ] [Action 2]

### Long-term (Methodology Update)
- [ ] [Action 1]
- [ ] [Action 2]

## Lessons Learned

### What Worked Well
- [Positive observation 1]

### What Didn't Work
- [Issue 1]

### What We'll Do Differently
- [Change 1]

## Artifacts Created

| Type | Name | Purpose |
|------|------|---------|
| Prevention Rule | [name] | [purpose] |
| Skill Update (proposed) | [skill] | [change — see Proposed Skill Diff] |
| Quality Gate | [gate] | [addition] |

## Proposed Skill Diff (optional — manual gate)

> Changes to `.claude/` are proposals only — never auto-apply; user approves first.

**Target**: `[.claude/path/to/file.md]`

Old:
```
[exact current text]
```

New:
```
[exact replacement text]
```

## Follow-up Actions

| Action | Owner | Due Date | Status |
|--------|-------|----------|--------|
| [Action] | [Who] | [When] | pending/done |
```

## Learning Index Template

```markdown
# Lessons Learned Index

Last updated: [YYYY-MM-DD]

## Quick Stats

| Metric | Count |
|--------|-------|
| Success Patterns | [N] |
| Prevention Rules | [N] |
| Post-Mortems | [N] |

## Recent Lessons

| Date | Type | Name | Context | Impact |
|------|------|------|---------|--------|
| [Date] | [Type] | [Name](link) | [Context] | [Impact] |

## By Category

### Development
| Name | Type | Key Insight |
|------|------|-------------|
| [Name](link) | [Type] | [One-liner] |

### Research
| Name | Type | Key Insight |
|------|------|-------------|
| [Name](link) | [Type] | [One-liner] |

### Product
| Name | Type | Key Insight |
|------|------|-------------|
| [Name](link) | [Type] | [One-liner] |

## By Severity (Rules Only)

### Critical
- [Rule name](link): [Brief description]

### High
- [Rule name](link): [Brief description]

## Search Tags

| Tag | Lessons |
|-----|---------|
| `api` | [lesson1], [lesson2] |
| `testing` | [lesson1] |
| `research` | [lesson1], [lesson2] |
```

## Five Whys Template

```markdown
## 5 Whys: [Problem Name]

**Problem Statement**: [Clear, specific description]

**Analysis**:

1. Why did [problem] occur?
   → [First-level cause]

2. Why did [first-level cause] happen?
   → [Second-level cause]

3. Why did [second-level cause] happen?
   → [Third-level cause]

4. Why did [third-level cause] happen?
   → [Fourth-level cause]

5. Why did [fourth-level cause] happen?
   → [Root cause]

**Root Cause**: [Final determination]

**Verification**:
- Does fixing the root cause prevent the problem? [Y/N]
- Are there multiple root causes? [Y/N - if yes, repeat analysis]

**Countermeasure**:
- Immediate: [What to do now]
- Preventive: [What to add to methodology]
```
