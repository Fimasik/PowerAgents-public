# Code Review Report Template

Standard template for structured code reviews with security and quality checklists.

## Template Structure

```markdown
# Code Review: [Branch/PR Name]

**Reviewer**: Claude Code
**Date**: YYYY-MM-DD
**Files Reviewed**: [count]
**Lines Changed**: +[added] / -[removed]

---

## Summary

| Metric | Value |
|--------|-------|
| **Overall Score** | [X]/100 |
| **Recommendation** | Approve / Approve with Comments / Request Changes / Block |
| **Critical Issues** | [count] |
| **Important Suggestions** | [count] |

**One-line summary**: [Brief description of the changes and overall quality]

---

## Critical Issues (Must Fix)

> These issues MUST be resolved before merge.

### Issue 1: [Title]

- **Severity**: Critical
- **Category**: Security / Logic / Performance / Breaking Change
- **File**: `path/to/file.ts:123`
- **Description**: [What's wrong and why it's critical]
- **Current Code**:
  ```typescript
  // Problematic code
  ```
- **Suggested Fix**:
  ```typescript
  // Fixed code
  ```

### Issue 2: [Title]

[Same structure]

---

## Important Suggestions (Should Fix)

> These improve quality significantly and should be addressed.

### Suggestion 1: [Title]

- **Severity**: Important
- **Category**: Best Practice / Maintainability / Performance
- **File**: `path/to/file.ts:45`
- **Description**: [What could be improved]
- **Suggested Change**:
  ```typescript
  // Improved code
  ```

---

## Nice to Have (Optional)

> Minor improvements that can be addressed now or later.

- [ ] `file.ts:12` - Consider extracting to a constant
- [ ] `component.tsx:34` - Could benefit from memoization
- [ ] `utils.ts:56` - Typo in comment: "recieve" → "receive"

---

## Security Checklist

> **Context-aware:** Only show checks relevant to the code being reviewed.
> For docs/config-only changes, use: "Security Checklist: [PASS] Not applicable (no runtime code)"

| Check | Status | Notes |
|-------|--------|-------|
| No hardcoded secrets | [PASS] / [FAIL] / N/A | [Notes] |
| Input validation present | [PASS] / [FAIL] / N/A | [Notes — skip if no user input] |
| SQL injection prevention | [PASS] / [FAIL] / N/A | [Notes — skip if no DB code] |
| XSS prevention | [PASS] / [FAIL] / N/A | [Notes — skip if no HTML rendering] |
| Authentication checks | [PASS] / [FAIL] / N/A | [Notes — skip if no protected routes] |
| Authorization checks | [PASS] / [FAIL] / N/A | [Notes — skip if no data access] |
| CSRF protection | [PASS] / [FAIL] / N/A | [Notes — skip if no forms] |
| Sensitive data handling | [PASS] / [FAIL] / N/A | [Notes — skip if no PII] |

**N/A Explanation (required if 3+ items N/A):**
> [Brief reason why security checks don't apply, e.g., "Backend config change only"]

---

## Performance Checklist

> **Context-aware:** Only show checks relevant to the code being reviewed.
> For docs/config-only changes, use: "Performance Checklist: [PASS] Not applicable (no runtime code)"

| Check | Status | Notes |
|-------|--------|-------|
| No N+1 queries | [PASS] / [FAIL] / N/A | [Notes — skip if no DB code] |
| Proper indexing | [PASS] / [FAIL] / N/A | [Notes — skip if no queries] |
| Efficient algorithms | [PASS] / [FAIL] / N/A | [Notes — skip if no data processing] |
| No memory leaks | [PASS] / [FAIL] / N/A | [Notes — skip if no long-running code] |
| Bundle size impact | [PASS] / [FAIL] / N/A | [Notes — skip if no frontend] |
| Lazy loading used | [PASS] / [FAIL] / N/A | [Notes — skip if no frontend] |

**N/A Explanation (required if 3+ items N/A):**
> [Brief reason why performance checks don't apply]

---

## Code Quality Checklist

| Check | Status | Notes |
|-------|--------|-------|
| TypeScript: No `any` types | [PASS] / [FAIL] | [Notes] |
| TypeScript: Strict compliance | [PASS] / [FAIL] | [Notes] |
| Linting: No errors | [PASS] / [FAIL] | [Notes] |
| Tests: New code covered | [PASS] / [FAIL] | [Notes] |
| Naming: Clear and consistent | [PASS] / [FAIL] | [Notes] |
| Comments: Where needed | [PASS] / [FAIL] | [Notes] |
| Error handling: Comprehensive | [PASS] / [FAIL] | [Notes] |

---

## Accessibility Checklist (UI Changes)

| Check | Status | Notes |
|-------|--------|-------|
| Semantic HTML used | [PASS] / [FAIL] / N/A | [Notes] |
| ARIA labels present | [PASS] / [FAIL] / N/A | [Notes] |
| Keyboard navigation works | [PASS] / [FAIL] / N/A | [Notes] |
| Focus management correct | [PASS] / [FAIL] / N/A | [Notes] |
| Color contrast sufficient | [PASS] / [FAIL] / N/A | [Notes] |
| Touch targets adequate | [PASS] / [FAIL] / N/A | [Notes] |

---

## Positive Highlights

> Acknowledge good patterns and practices found in the code.

- [Good pattern or practice observed]
- [Well-structured code or approach]
- [Excellent test coverage]

---

## Files Reviewed

| File | Changes | Issues |
|------|---------|--------|
| `path/to/file1.ts` | +50/-10 | 1 critical |
| `path/to/file2.tsx` | +100/-25 | 2 suggestions |
| `path/to/file3.ts` | +20/-5 | Clean |

---

## Next Steps

1. [ ] Address critical issues before merge
2. [ ] Consider important suggestions
3. [ ] [Specific follow-up action]
4. [ ] Re-request review after changes

---

## Additional Notes

[Any context, explanations, or discussion points not covered above]
```

## Scoring Guide

| Score | Quality | Recommendation |
|-------|---------|----------------|
| 90-100 | Excellent | Approve |
| 80-89 | Good | Approve with minor comments |
| 70-79 | Acceptable | Approve with suggestions |
| 60-69 | Needs Work | Request changes |
| < 60 | Poor | Block merge, major rework needed |

### Score Components

| Component | Max Points | Criteria |
|-----------|------------|----------|
| Security | 25 | No vulnerabilities |
| Correctness | 25 | Logic works correctly |
| Quality | 20 | Clean, maintainable code |
| Performance | 15 | Efficient implementation |
| Testing | 15 | Adequate test coverage |

## Issue Severity Levels

| Level | Description | Action |
|-------|-------------|--------|
| **Critical** | Security vulnerability, data loss risk, breaking change | Must fix before merge |
| **Important** | Significant quality issue, best practice violation | Should fix before merge |
| **Minor** | Style, optimization, minor improvements | Can fix later |

## Usage Notes

- Review systematically: security → logic → performance → quality
- Always check the security checklist for any code touching auth or data
- Note positive patterns to encourage good practices
- Be specific with file paths and line numbers
- Provide code examples for suggested fixes
