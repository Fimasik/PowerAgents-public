---
name: verification
description: Use whenever someone claims work is done or asks whether it can be closed, merged or shipped ("можно закрывать?", "проверь, готово ли", "is this done", "ready to merge?"), before claiming any work complete, and when validating research, product analysis or a hypothesis. Evidence-based completion verification (Evidence Gate) with two lenses - delivery (code - build/tests/diff vs spec/blast radius) and discovery (product - completeness, counter-evidence, assumptions, falsifiability) - ending in a PROCEED/FIX/BLOCKED verdict. Source of truth for /pizdej.
---

# Verification (Pizdej Protocol)

Core question: **"What did we miss and did we lose anything?"**

No percentage scores, no weighted gates — every check is binary with evidence,
the verdict is the worst unresolved finding.

## The Iron Law: Evidence Gate

A claim without evidence is not a finding — it is a guess.

| Claim | Required evidence |
|-------|-------------------|
| "Tests pass" | Test runner exit line (e.g. `42 passed, 0 failed`) |
| "Build works" | Build command exit status |
| "Criterion implemented" | `file:line` where + test that covers it |
| "All segments covered" | Enumerated list vs source list |
| "All sections present" | Per-field counts vs instance count — a section that exists is not a section that is filled |
| "Counter-evidence considered" | The actual counter-source found and its disposition |
| "Hypothesis is testable" | Metric + success threshold + kill criterion quoted from the doc |

If evidence cannot be produced, the check FAILS — mark `[?]`, never guess.

**Evidence pack** (`tools/pa/evidence.py pack`): accepted evidence for "tests pass", "build
works" and what changed — check commands with exit codes and output tails, `git diff --stat`,
the diff capped per file, the blast radius. It is script output, not the author's account; read
it after deriving criteria from the spec, and re-run a result only when it contradicts the code.

**Risk rule — verdict without a model** (no agent, no saved report). It holds only when ALL of
these Summary lines of an evidence pack built with `--prd` (`tools/pa/evidence.py pack`) hold:
`Risk: low` (the PRD's `risk: low`); `Status` is not `shipped`; `Checks green: yes` (at least one
check ran, none failed); `Changed lines` between 1 and 150; `Files not inlined: 0`;
`Outside touch: none`; and no `Base warning` line. Verdict **PROCEED (mechanical)**; the answer
names the rule and the pack file as the evidence, and lists manual checks as not verified.
Anything else — a red or missing check, any other risk, a shipped PRD, no PRD, an empty or bigger
diff, content not inlined, a file outside `touch`, a base warning — goes to the evaluator. Low risk
is the PRD author's claim.

## Verdicts

A verdict describes **one round**, not the loop. Keep the two apart — conflating them is how a round
with open findings gets read as a finished job.

- **PROCEED** — `findings` is empty. Nits alone still PROCEED.
- **FIX** — `findings` is non-empty, whatever the severities. A round returning only `medium` items is
  FIX, not PROCEED: something was found and something must be done about it. Whether that means
  re-dispatching or fixing and stopping is decided by the table below, not by the verdict.
- **BLOCKED** — evidence cannot be obtained or a finding has no known fix; needs the user.

The **loop** ends either on a PROCEED round or on the third row of the table below. Report which,
because "no findings left" and "only my own patch's findings left" are different states to hand over.

## Blind Criteria Derivation (anti-Goodhart)

The lens checklists below are visible to the generator (same repo), and a
static checklist can be optimized against — treat it as the floor, not the
whole check. Before reading the work itself (diff, report, results), derive
your own checks from the spec alone: what must be true for this to be
complete, and what evidence would prove it false? Then verify against BOTH
the derived checks and the lens checklist. A derived check the work cannot
answer = finding.

The spec and any reference artifacts are inputs to derive *from*, but the
dispatcher's *classifications* of them are not ground truth. When a load-bearing
label reaches you as background — "the spec requires X," "the predecessor ends
on Y," "artifact Z is of kind W" — treat it as a claim to confirm against the
named file before any finding depends on it, exactly as you would the author's
summary of the subject. Re-derive load-bearing labels only (ones a finding turns
on); re-verifying every incidental descriptor makes passes slow and noisy.

## Lens Selection

| Subject | Lens |
|---------|------|
| Code: feature, bugfix, refactor, config | **Delivery** |
| Research, PRD, analysis, estimate, hypothesis, marketing artifact | **Discovery** |
| Mixed (e.g. PRD + implementation) | Both |

## Delivery Lens

1. **Mechanical checks ran** — build, tests, lint actually executed in this session; capture exit lines.
2. **Diff vs spec** — every acceptance criterion maps to `file:line` + covering test; every "files to modify" entry appears in the diff. Untouched expected file = finding.
3. **Blast radius** — for PowerAgents artifacts run `python3 scripts/blast_radius.py --changed`; otherwise scan direct dependents of changed code.
4. **Regression surface** — what else calls the changed paths; was it exercised?
5. **Skeptic pass** — what breaks at 3am Sunday? Untested assumption? Error path that swallows?

## Discovery Lens

1. **Completeness vs goal** — every question in the task answered; every claimed-covered set (segments, jobs, options, files) enumerated against its source.
2. **Counter-evidence** — was disconfirming evidence actively searched? What would prove this wrong?
3. **Assumptions** — surfaced explicitly and labeled, not embedded as facts.
4. **Falsifiability** (hypotheses/plans) — metric, success threshold, and kill criterion defined BEFORE launch; "we'll see how it goes" = finding.
5. **Source quality** — key claims traceable to sources with dates; single-source critical claims flagged.
6. **Bias quick-check** — anchoring on first solution, confirmation bias in source selection. Load `cognitive-bias-detector` only for high-stakes decisions (the `evaluator` has no Skill tool: it reads that skill's SKILL.md by path).

## Complexity Scaling

| Complexity | Indicators | Depth |
|------------|-----------|-------|
| TRIVIAL | 1 file, <20 lines, docs/config | Inline 3-point self-check; no agent, no report |
| SIMPLE | 2–3 files, isolated | One `evaluator` dispatch, abbreviated report |
| MODERATE/COMPLEX | 4+ files or architectural / multi-section analysis | One `evaluator` dispatch, full lens checklist |

A PRD whose pack meets the Risk rule above gets the mechanical verdict instead of a dispatch, whatever its row.

## Evaluator Output Contract

The evaluator agent returns **raw JSON only** (its final message is data, not a document):

```json
{
  "verdict": "PROCEED | FIX | BLOCKED",
  "confidence": "high | medium | low",
  "findings": [
    {"check": "diff-vs-spec", "status": "fail | not-run", "severity": "high",
     "origin": "pre-existing | fix-introduced",
     "evidence": "criterion C3 has no implementation; grep found no handler",
     "fix": "implement X in src/foo.ts handleY()"}
  ],
  "nits": ["polish-level items, one clause each — never their own finding object"],
  "missed": ["what the author did not consider, one line each"],
  "passed": "one-line summary of checks that passed"
}
```

**`findings` carries `high` and `medium` only.** A `low` item — something that changes no behavior,
no decision and no build outcome — goes in `nits` as one clause. If you are unsure whether an item is
a nit, it is a finding. This is a reporting floor, not a severity redefinition: it stops a round of
three typos from reading like a round of three problems.

**`origin` is required from the second round onward**, when the dispatch names what the previous fix
changed. `fix-introduced` = this finding exists because of that patch; `pre-existing` = it was in the
work before. On a first-round dispatch there is no patch, so the field is omitted.

`origin` is load-bearing — the stopping rule reads it — so it must rest on evidence like any other
claim, not on the orchestrator's say-so. **The re-dispatch tail (or the continuation message, when `/pizdej` continues the same evaluator with `SendMessage`) must carry a verifiable pointer to
what changed**: a commit range, a diff hunk, or exact before/after quotes. Prose alone ("I rewrote
the decomposition argument") is not checkable, and an evaluator that cannot reconstruct the prior
state cannot classify against it. When the pointer is missing or the classification is genuinely
unclear, answer `pre-existing`: the two errors are not symmetric — a wrong `pre-existing` costs one
extra round, a wrong `fix-introduced` ends the loop with a live defect still in the work.

## When to Stop Re-Verifying

**Which loops this governs**: any loop that re-dispatches or continues the `evaluator` and reads its verdict ("re-dispatch" below covers both) —
`/pizdej`, `/watch`, `/hypothesis`, `/research`. `/ship`'s GATE 2 `fix → re-evaluate`
cycle is governed too — it re-dispatches
the same evaluator and reads its verdict — with one difference worth stating: the operator initiates
each round there, so the table informs their decision instead of replacing it.

A loop driven by a different agent is not covered, because the table needs both `severity` and
`origin` and these supply at most one. `/create-prd`'s `general-purpose` PRD-authoring
regeneration supplies neither — it returns PASS/FAIL and regenerated drafts.
`/ship`'s code-review auto-fix supplies severity but not `origin`, which is enough to find a
`high` and not enough to tell rows 2 and 3 apart, so it keeps a fixed count. Those keep fixed attempt
counts — but each must name what happens when the count runs out: a cap with no stated exit is
how a loop falls through into the next gate with the finding still open.

The number of rounds is not fixed and must not be guessed. Read it off the round you just got back.

| The round you just received | What it means | Do |
|---|---|---|
| Any `high` | A real defect is still open | Fix, re-dispatch |
| No `high`, ≥1 `pre-existing` `medium` | The reviewer is still mining the original work — there is more in there | Fix, re-dispatch |
| No `high`, every `medium` is `fix-introduced` | The loop is now generating its own work | Fix, verify mechanically, **stop** |
| No findings | Done | **Stop** |

A `budget` finding (`status: not-run`, a derived check the call budget cut off) is `pre-existing` — the work
under it was never reviewed — so it lands in row 2: continue the same evaluator with a fresh budget for
those checks; there is nothing to fix.

The third row is the one that ends loops. Once every remaining finding traces to the previous patch,
each further round mostly reviews edits made to satisfy the round before it — a process with no
natural end. Stopping there is a fact about the findings, not a judgment call or a patience budget.

Two signals worth acting on rather than iterating through:

- **Pre-existing `high` findings appearing in round 3 or later** mean the early rounds were shallow,
  not that the work is deteriorating. Ask why the first pass missed them before fixing the finding.
- **Round-over-round finding count rising while severity falls** is what a healthy late loop looks
  like — the reviewer has run out of important things to say. Count is not the convergence signal;
  the highest open severity is.

Whatever ends the loop, say in the report which rows of the table applied and whether the final state
was reviewed or only mechanically checked.

## Output Rules (orchestrator side)

1. **Findings-only** — passed checks get the single `passed` line, never a table of OKs.
2. **No echo** — reference `file:line`, never quote file contents or diffs.
3. **Write once** — one saved report per run: `product/review/YYYY-MM-DD_[slug]-pizdej.md` rendered from the JSON. Chat shows a ≤5-line verdict + report path. Do not restate the report in chat.
4. **One evaluator, fresh context** — never verify your own work inline for SIMPLE+ (the risk rule's mechanical verdict is a script result, not an inline review); the value is the unbiased context. Keep the dispatch prompt's prefix stable (subject/diff at the tail) for cache reuse.
