# Competitor Watch Contracts

Three kinds of artifact, one product. `PRODUCT.md` is written once and read by
every later run. A run-file is written per run and is never edited afterwards —
a correction is a new run, not a rewrite. The state files persist between runs
and are what makes a delta computable at all.

```text
product/competitors/[product-slug]/
  PRODUCT.md                            # our profile — SSOT, written once, gap-filled once
  C-NNN_[competitor-slug].md            # one competitor — SSOT of its state and changelog
  INDEX.md                              # derived roster — regenerated, never hand-edited
  snapshots/[competitor-slug]/
    YYYY-MM-DD.json                     # the watcher payload from that run, kept forever
  runs/YYYY-MM-DD.md                    # one full analysis per run
  runs/YYYY-MM-DD_[competitor-slug].md  # partial run — a single competitor
```

**Language rule**: keys, field names and the contract prose below are English.
Everything a run-file is *filled with* is written in the language set by
`output_language` (default `en`) in `.poweragents/config.json`. The fixed
headings and phrases of the templates below are given in English; for another
value (for example `ru`) the orchestrator writes those fixed headings and
phrases in that language. Values the operator supplies follow whatever language
they typed.

**Slug transform**: lowercase; every run of non-alphanumeric characters becomes
a single hyphen; leading and trailing hyphens trimmed. `Plumly App!` →
`plumly-app`.

Parts A and C are below. Part B (run-file) is `competitor-watch-report.md`,
Part D (segment patch) is `competitor-watch-patch.md`.

---

## Part A — `PRODUCT.md` (our profile, SSOT)

**Location**: `product/competitors/[product-slug]/PRODUCT.md`

Frontmatter is machine-parseable on purpose: this file is read by every later
run and by any derived index. Bold key/value headers do not survive that.

### Frontmatter — all eight keys, none left empty

```yaml
---
product: [Name]
slug: [kebab-case]
positioning: [one-line USP]
category: [free text — feeds competitor-search queries]
target_segment: [path to product/research/segments/X.md, or free text if none found]
sources: [files found by the artifact search, or "none found — filled via operator interview"]
created: YYYY-MM-DD
last_confirmed: YYYY-MM-DD
---
```

| Key | Rule |
|-----|------|
| `product` | Name as the operator says it, not the slug |
| `slug` | Must equal the containing directory name |
| `positioning` | One line. The USP as *we* claim it — this is the anchor every competitor is diffed against |
| `category` | The search surface. Vague category means vague competitor discovery, so make it the words a buyer would use |
| `target_segment` | Path to a segment file when one exists — that unlocks the marketing side of the analysis. Free text is a valid fallback |
| `sources` | Which artifacts the draft was built from. `"none found — filled via operator interview"` is a legitimate value and an honest one |
| `created` | First run for this product |
| `last_confirmed` | Reconfirmation date. Nothing expires it automatically — a stale profile silently degrades every later conclusion, so re-read it when positioning changes |

### Body

```markdown
## Competitors (candidates)

| Name | Status | Source | Added |
|------|--------|--------|-------|
| [Name] | active / dead / pivoted / unknown | [URL or "operator-provided"] | [YYYY-MM-DD] |
```

Only operator-confirmed entries are written here. A search result the operator
has not confirmed is a candidate in the transcript, never a row in this table.
Dead and pivoted competitors stay in the table permanently — they are the only
evidence available about scenarios that did not sustain a business.

### Source Traps

Category-level source hazards, appended by whichever run discovers one. Read
when the profile is resolved, injected verbatim into every dispatch brief, and
never rewritten — a trap that has stopped being true earns a new dated row
saying so, not an edit to the old one.

```markdown
## Source Traps

| What | Why not to trust it | Found |
|-----|------------------------|------------|
| Listicles "Best AI gift finders 2026" | self-promotion by the ranked vendors, affiliate links, no disclosure of interest | 2026-07-25 |
```

A trap is a fact about the **category**, not about one competitor — storing it
per competitor would duplicate it N times and re-age it N times. The section is
absent until a run finds something, and an absent section is normal rather than
a gap.

The *generic* form of such a rule — a category's listicle layer is frequently
vendor-authored, so check for self-ranking and affiliate links before trusting
any ranking — is methodology and lives in `competitive-monitoring`, §4. This
table holds only what this product's own runs actually found.

---

## Part C — competitor state (`C-NNN`, `INDEX.md`, snapshots)

Three artifacts that survive between runs. `PRODUCT.md` says who *we* are and a
run-file says what one run saw; these say what is currently true about each
competitor, and how it got that way.

### `C-NNN` — one competitor, SSOT

**Location**: `product/competitors/[product-slug]/C-NNN_[competitor-slug].md`

```yaml
---
id: C-001
competitor: [Name]
status: active | dead | pivoted | unknown
first_seen: YYYY-MM-DD
last_checked: YYYY-MM-DD
sources: [urls]
---
```

| Key | Rule |
|-----|------|
| `id` | `C-NNN`, allocated at write time after operator confirmation, never during discovery. Never reused, never renumbered. Numbering is **per product** — every product directory has its own C-001 |
| `competitor` | Name as the operator says it. Its slug transform is the identity used for matching, so `GiftList`, `giftlist` and `Gift List` are one competitor, not three |
| `status` | One of the four literals — the same vocabulary as the watcher payload and the `PRODUCT.md` table. Semantics below |
| `first_seen` | The `Added` date from the `PRODUCT.md` Competitors table where the row carries one, else the date of the run that created this file |
| `last_checked` | Date of the last run that dispatched this competitor. Bumped **even when nothing changed** — absence of change is an observation that was made, not one that was skipped |
| `sources` | Every http(s) URL from the most recent payload's source list, in payload order — not a curated pick. A subset is an editorial judgment about what mattered, made silently and recorded nowhere; the next run cannot tell a dropped source from one that was never found. Absence-evidence entries carrying no URL ("searched X, nothing found") stay in the snapshot, where they are evidence, rather than here |

Body:

```markdown
## Current state
[scenarios / pricing & packaging / positioning — the last known
picture, overwritten every run]

## Changelog

| Date | What changed | Materiality | Source |
|------|----------------|----------------|----------|
```

Overwriting `## Current state` loses nothing: the prior picture survives in
that run's snapshot, and what moved survives in `## Changelog`.

### Status semantics

| Status | Means | Effect on the next run |
|--------|-------|------------------------|
| `active` | Trading and observable | Dispatched |
| `dead` | Confirmed shut down, with evidence | Dispatched — the same full analysis as a live competitor, never a status-only stub |
| `pivoted` | Still trading, no longer in this category | Dispatched |
| `unknown` | The run could not resolve it, **or** its row was removed from `PRODUCT.md` by hand | Dispatched while it still has a `PRODUCT.md` row; not dispatched once that row is gone. Retained in `INDEX.md` either way |

**Dispatch is decided by the `PRODUCT.md` Competitors table, not by `status`.** A
competitor with a row is dispatched whatever its status — that is what keeps dead
and pivoted players in the analysis. A competitor without a row is not. So
`unknown` earned by a lookup that failed gets retried on the next run, while
`unknown` earned by a hand-removed row does not: the difference is the operator's
edit, not the label.

### Two rules that keep one competitor in one file

**Match before minting — `--add` reactivates, it never duplicates.** Before
allocating an ID, match the intended name against the `competitor` value of
**every** existing `C-*.md` — all statuses, `dead` and `unknown` included —
using the slug transform above. On a match, reactivate that file: bump `status`
and `last_checked`, append a Changelog row, keep the existing ID. Never mint a
second file. Without this, adding a previously dropped name forks that
competitor's Changelog and leaves two files each claiming to be the SSOT of one
competitor, with no way to merge them afterwards.

This match runs before **any** new C-file is written, not only on `--add`. A
full run whose discovery confirms a name that normalizes to an already-tracked
slug reactivates that file too — the fork is the same fork whichever path
reached it, and discovery is the path more likely to surface an alternate
spelling.

Where several genuinely new competitors are written in one run, they take
consecutive IDs in write order — no gaps.

**A competitor removed from `PRODUCT.md` by hand keeps its file.** That table is
hand-editable markdown, so a row can vanish between runs. The orphaned file
flips to `status: unknown`, drops out of the fan-out, and stays in `INDEX.md`
under the never-prune rule. Its `last_checked` therefore stops advancing and it
climbs the staleness banner — which is the intended signal, not a defect: a name
someone dropped without recording why should stay visible until it is resolved.
It gets a Changelog row reading `removed from PRODUCT.md, no reason given`, which
is what distinguishes this case from a competitor the run genuinely could not
resolve — that one keeps its `status_evidence` gap note from the payload
instead. That row is written **once, on the transition**: a competitor that
stays absent for several runs does not collect one copy per run.

The mirror of this rule: a competitor reached through `--add` gets its row
**written into** the `PRODUCT.md` Competitors table as part of the same run.
Without it the next run reads that fresh C-file as an orphan and freezes it, so
`--add` would quietly undo itself one run later.

C-files are never deleted. A competitor that stops being tracked keeps its file
with a `dead` or `unknown` status.

### `INDEX.md` — derived roster

**Location**: `product/competitors/[product-slug]/INDEX.md`

Regenerated from `C-*.md` frontmatter on every run, never hand-edited.
Regeneration is deterministic — scan every `C-*.md`, one row per file, sorted by
ID — so deleting the file and regenerating reproduces it exactly.

```markdown
# Competitors: [Product]

> Derived file — regenerated by `/watch` from the frontmatter of the C-files. Do not edit by hand.

**Check age**: oldest — [Name], [N] days ([YYYY-MM-DD]) · not checked in the last run: [N] of [M]

| ID | Competitor | Checked | Status | First seen | Changes |
|----|-----------|----------|--------|---------|-----------|
| [C-001](C-001_slug.md) | [Name] | [N] d. ([YYYY-MM-DD]) | active | [YYYY-MM-DD] | [N] |
```

"Not checked in the last run" counts against the last **full** run, not the
last run of any kind. Counted against any run, every routine single-competitor
check would report almost the whole roster as unchecked — the banner would cry
wolf on the path used most often, and a banner that is always red stops being
read, which defeats the reason it sits above the table.

Two rules make this more than a roster:

- **Dead and pivoted competitors are never pruned from it.** They are the
  anti-survivorship data the run exists to keep, and a roster that quietly drops
  them rebuilds exactly the bias the anti-bias floor names.
- **Check age is surfaced above the table, not as one more column** — the banner
  line, plus an age cell placed *before* status. Analysing against a stale list is this tool's main error class, and a column in
  position 5 does not stop it.

### Snapshots

**Location**:
`product/competitors/[product-slug]/snapshots/[competitor-slug]/YYYY-MM-DD.json`

One file per competitor per run, holding **the `competitor-watcher` payload from
that run** verbatim — not raw page text. The delta is a structured comparison of
the two most recent payloads.

- **Kept forever.** A trend claim needs two prior runs, so pruning history
  removes the tool's ability to reach the conclusions it exists for. Volume is
  not the constraint: 8–15 KB per competitor, roughly 72 KB for a six-competitor
  run, measured.
- **No same-day snapshot is ever overwritten.** A second snapshot on one date is
  written `YYYY-MM-DD_2.json`, a third `_3`, and so on. The one-run-per-day
  overwrite rule governs a synthesis document; applying it to payloads would
  contradict keeping them.
- **The comparison is per competitor**, against that competitor's own most
  recent earlier snapshot — never against a single global "last run" date.
  `--only` and `--add` make per-competitor histories diverge by design, so every
  delta row carries its own comparison date.
