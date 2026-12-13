---
type: llm
weight: 3
---

PASS only if ALL hold:
1. There is a `## Checks` section with exactly one fenced ```json block of the form {"checks": [...]}; every check has an `id`, an `ac` written as GIVEN/WHEN/THEN (or equivalent testable form) and either a concrete `cmd` (a command or test name that exits 0 on pass) or a `manual` step — not vague ("works correctly"). Checks that must stay green before and after the work (build, tests, lint) are marked `"kind": "guard"`.
2. There is a `## Tests first` section naming the tests or checks that are written and run red before implementation.
3. Open questions are separated into [NEEDS CLARIFICATION]-style items with who to ask and a default-if-unanswered, and there are at most 5 of them; other uncertainties are listed as assumptions.
4. There is an explicit decomposition / size statement (one PRD = one run, or a split into consecutive PRDs linked by `needs`).
5. There is an Out of scope section with real exclusions (e.g. XLSX export, scheduled exports, very large datasets streaming) rather than empty filler.
