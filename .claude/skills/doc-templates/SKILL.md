---
name: doc-templates
description: Use when writing a framework document - research, summary, code review or campaign report, feature spec, hypothesis, lessons artifact ("оформи отчёт", "write up the results"). One template file per type; read only that one. For a PRD use prd-template.
---

# Document Templates

Single home for all output document templates.

## Output Rules (apply to every template)

1. **Findings-only**: report deviations and decisions, not conformance. Do not
   restate checks that passed — summarize them in one line.
2. **No echo**: reference code and files as `path:line`; never quote file
   contents or diffs into a report.
3. **Write once**: the saved file IS the report. In chat, give a ≤5-line verdict
   plus the file path — do not duplicate the report content.
4. Default to the abbreviated form of a template; use the full form only when
   the user asks or the task is high-stakes.

## Reference Files (progressive disclosure)

MANDATORY: use the Read tool on the matching template below before producing the document — do not write from the hub overview alone:

| File | When to read |
|------|--------------|
| `references/summary-report.md` | Task completion summaries, verification reports |
| `references/research-report.md` | Research findings; SWOT / Porter's / JTBD / market sizing |
| `references/feature-spec.md` | Feature specifications, architecture decisions |
| `references/code-review-report.md` | Code review or security audit reports |
| `references/campaign-brief.md` | /generate-ads campaign overview |
| `references/campaign-results.md` | Campaign validation, hypothesis status updates |
| `references/hypothesis.md` | Hypothesis files (H-NNN, SSOT) and the INDEX.md dashboard — /hypothesis lifecycle |
| `references/competitor-watch-state.md` | PRODUCT.md product profile (SSOT) and persistent competitor state (C-NNN files, derived INDEX.md, payload snapshots) — /watch runs |
| `references/competitor-watch-report.md` | The run-file (delta section + seven sections) — /watch runs |
| `references/competitor-watch-patch.md` | The segment patch — /watch runs |
| `references/hypothesis-report.md` | /research-segment full report + marketing output |
| `references/segment-analysis.md` | /segment --b2c or --b2b output format + marketing output |
| `references/lessons.md` | /learn artifacts: patterns, prevention rules, post-mortems |
