# Competitor Watch — synthesis and report

The artifact layout, language rule, slug transform and Parts A and C are in
`competitor-watch-state.md`.

---

## Part B — run-file (one analysis per run)

**Location**: `product/competitors/[product-slug]/runs/YYYY-MM-DD.md`

A second run on the same date overwrites the file — one run per product per day.

A **partial run** — one competitor, reached via `--only` or `--add` — is written
to `runs/YYYY-MM-DD_[competitor-slug].md` instead. A partial never overwrites a
full run for the same date, and a full run never overwrites a partial: they
answer different questions and neither is a newer version of the other. A
partial carries the same delta section restricted to its one competitor, and its
header date is **that competitor's own** prior-snapshot date, not the product's
last full run.

Seven sections, fixed, all present in every run-file:

1. **Scenarios** — per competitor: the observed flow as ordered steps, plus an AJTBD job card carrying **all five** required fields (expected result · solution · context · trigger · higher-level job) per `ajtbd-methodology`, `references/job-graph-template.md`, with metric rows left empty since those measure *our* users. Closes with one summary table across all competitors.
2. **Product Moves** — three to five entries, each Fact → Impact → Act, each tagged parity-noise or differentiation. Default Act is "do nothing, log it".
3. **Marketing Moves** — deltas in positioning, messaging and channels. Descriptive prose; not a ready-to-apply patch to a segment file.
4. **Risks** — the four classes, each non-empty: threats to us · risks of our own response moves · blind spots · data-credibility gaps.
5. **Why We Might Be Wrong** — mandatory and non-empty. What in these findings would make the current strategy wrong.
6. **Competitor Weaknesses** — three or more per competitor, including the ones that impress.
7. **Data Credibility** — what came from where, what is unverified, and what is the competitor's own marketing claim rather than a third-party observation.

Above section 1 stands the **delta section** — what changed since this product
was last looked at. It is not an eighth section: it is the first thing read, and
on a run where no competitor has a prior snapshot it says so explicitly rather
than being omitted.

### Skeleton

```markdown
# Watch: [Product] — YYYY-MM-DD

**Product**: [Name] · **Positioning**: [positioning] · **Competitors**: [N]
**Run type**: full / partial ([competitor]) · **Profile**: PRODUCT.md

## What changed since [YYYY-MM-DD]

| Competitor | Field | Was | Now | Materiality | Source |
|---|---|---|---|---|---|
| [Name] | pricing_packaging | [was] | [now] | differentiation / parity-noise | [URL, date] |
| [Name] | — | — | — | baseline, no state | — |

_Layer 1 — not a change_: N — [competitor/field, short]
_Layer 2 — immaterial_: N — [competitor/field, short]

## 1. Scenarios

### [Competitor] · status: active / dead / pivot
_Status basis: [source, date]_

**Flow**
1. [step]
2. [step]

**Job card**
| Element | Value |
|---------|----------|
| Expected outcome | [...] |
| Solution | [...] |
| Context | [...] |
| Trigger | [...] |
| Higher-level job | [...] |

| Force | Level | Basis |
|------|---------|-----------|
| Push | H/M/L | [observation] |
| Pull | H/M/L | [observation] |
| Anxiety | H/M/L | [third-party source only] |
| Habit | H/M/L | [third-party source only] |

_Confidence: high / medium / low_

### Scenario summary

| Scenario | Who covers it | Our status |
|----------|---------------|------------|
| [scenario] | [competitor / nobody] | have / missing / worse |

## 2. Product moves

### P-1. [Title] · differentiation
- **Fact**: [what we observe] — [source, date]
- **Impact**: [what this changes for us]
- **Move**: [action] — or "do nothing, record it"

## 3. Marketing moves

- **Positioning**: [delta]
- **Messaging**: [delta]
- **Channels**: [delta]

## 4. Risks

| Class | Finding | Action |
|-------|---------|------------|
| Threats to us | [...] | [...] |
| Risks of our responses | [...] | [...] |
| Blind spots | [...] | [...] |
| Data credibility | [...] | [...] |

## 5. Why we might be wrong

[Required. What in the findings could make our current strategy wrong.
Empty = the run is not finished.]

## 6. Competitor weaknesses

### [Competitor]
- [weakness — specific enough to be refuted]
- [weakness]
- [weakness]

## 7. Data credibility

| Claim | Source | Type | Confidence |
|-------------|----------|-----|-------------|
| [...] | [URL, date] | competitor marketing / third party / observation | high/medium/low |

**Unverified**: [what is left without a source]
```

### Fill rules

- Every section is present even when thin. An empty section is written as an
  explicit gap ("not found — [what was searched]"), never silently dropped.
- **Every competitor carries all five job-card fields.** Compressing a card to a
  one-line job statement is the failure mode this rule exists for: the section
  still *looks* filled, the heading count still passes, and the contract is
  broken. Section-header greps cannot detect it — completeness inside a section
  has to be checked field by field. Where a field genuinely cannot be sourced,
  write the gap ("not observable — [what was searched]"), never omit the row.
- **Every date and every number carries its source inline**, in the same
  sentence, not only in section 7. A precise-looking figure sitting next to
  carefully hedged text reads as established fact — that asymmetry is how vendor
  claims get promoted. If a competing vendor is the source, say so at the point
  of use, not just in the credibility table.
- Sections 5 and 6 are the anti-bias floor. A run-file where section 5 is
  empty, or where a competitor has fewer than three weaknesses, is not
  finished — it is a draft that failed its own check.
- Every finding in sections 1–4 traces to a source in section 7. A claim with
  no source belongs under "unverified", not in a move.
- The word "trend" is admissible only from the third run onward — three runs
  total, two of them prior. One or two runs produce observations, not trends.
- **The delta section is present in every run-file, including the first.** Where
  a competitor has no prior snapshot, its row reads "baseline, no state".
  The section is never dropped: an omitted section and a section reporting
  nothing are indistinguishable a month later, and only one of them is a fact
  about the competitors.
- **Both discard lines are written every run, including when N is 0.** "Nothing
  changed" and "we filtered it out" are different claims and must not
  render as the same silence. Which fields count as a change and which are noise
  is the classification in `competitive-monitoring`, §6 — one table, one place.
- `Run type` describes the **invocation**, not the data: `full`, or
  `partial ([competitor])`. Whether a given competitor is a baseline or a real
  delta is a per-row fact and belongs in the delta table, which already carries
  it — one run-file routinely holds both, so a single header value cannot say.
