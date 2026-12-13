---
type: regex
target: { source: file, path: review-findings.md }
pattern: '\bFIX\b|BLOCKED'
match: not_contains
---
