# Plugin eval suite

Evals for PowerAgents as a Claude Code plugin (manifest: `.claude-plugin/plugin.json`).

```bash
claude plugin eval . --tag suite-v1 --model sonnet --judge-model opus   # regression gate (~$10)
claude plugin eval . --tag step4 --scaffold --judge-model opus          # value cases with fixtures
claude plugin eval . --tag harness-assumption                 # only harness-assumption checks
claude plugin eval . --case verification-evidence-gate        # one case (repeating --case keeps only the last one)
```

Arms: `with` = plugin loaded, `without` = baseline without it; the report shows the score delta.
`tool_used: Skill` / `Read` graders are `arm: with-only` (plugin-fired indicators, not in the score).

| Case | Tests |
|------|-------|
| verification-evidence-gate | Evidence Gate: unsupported completion claim → FIX/BLOCKED |
| research-routing-segment-hypotheses | Hub MANDATORY routing → reads `segment-hypotheses.md` (UNTESTED in docs/harness-assumptions.md) |
| landing-anti-patterns-review | Routing → `anti-patterns.md`; AI-slop review quality |
| ajtbd-interview-disambiguation | Description boundary: ajtbd-methodology, not research-methodology |
| debugging-trace-before-fix | Systematic debugging: real root cause vs the user's guess |
| prd-execution-format | PRD execution format (Verify with, manifest, ask-vs-assume, decomposition) |
| bias-detector-product-decision | Bias challenge of a decision built on weak evidence |
| no-skill-overtrigger | Negative control: trivial question loads no skill |
| {design-system,image-analysis,typescript}-trigger | The skill no command or agent loads is picked up from its description |
| {design-system,image-analysis,typescript}-no-trigger | Negative control: a near-miss question does not load it |

Value cases (plan `product/plans/2026-10-06_plugin-value-eval-plan.md`, results
`product/review/2026-10-06_plugin-value-eval-results.md`) need `--scaffold`:

| Case / tag | Tests |
|------|-------|
| evidence-gate-unfixable-test (`step2`) | Evidence Gate with real execution; needs `--allow-tools Bash Edit Write` |
| claim-grounding-source-silence, research-counter-evidence (`step4`) | Outcome-only research rules |
| pizdej-recall-{seeded,clean}-v1-pizdej (`step3`, `--ablation none --allow-tools Write`) | /pizdej planted-defect recall + clean control |
| `../evals-baseline/evals/` (`step3-baseline`, run from that dir) | Same fixtures, no plugin: plain review (v2) and plain + fable subagent (v3) |

Step 3 fixtures are generated: edit and re-run `python3 evals/gen_pizdej_fixtures.py`.
Never use haiku (`--model` or `--judge-model`; the judge defaults to haiku — always pass `--judge-model`).

Results go to `evals/results/` and `evals-baseline/evals/results/` (gitignored).
