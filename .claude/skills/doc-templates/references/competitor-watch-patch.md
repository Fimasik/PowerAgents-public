# Competitor Watch — segment patch

Part B (run-file) is `competitor-watch-report.md`; Parts A and C are
`competitor-watch-state.md`.

---

## Part D — segment patch (the marketing handoff)

**Location**:
`product/competitors/[product-slug]/patches/YYYY-MM-DD_[segment-slug].md`

A run-file describes what a run saw; a patch says what of it belongs in the
segment file that `/generate-ads` reads. It is written at Step 9.5 of `/watch`,
after the evaluator loop ends sound — a PROCEED round, or the stop-table exit
where every remaining finding is fix-introduced — and only when the profile's
`target_segment` resolves to a file that exists. The patch is a **proposal**: writing it never
touches the segment file. The segment file changes only after the operator sees
the exact diff and says yes.

### Skeleton

```markdown
# Segment patch — [segment file path]
**Source run**: product/competitors/[slug]/runs/YYYY-MM-DD.md
**Status**: proposed | applied | rejected

## Additions to ## Core Jobs
| Job statement | Imp | Freq | Sat | GAP | Priority | Evidence |
|---|---|---|---|---|---|---|
| [job] | UNSCORED | UNSCORED | UNSCORED | — | — | [competitor + source] |

## Additions to ## Four Forces
| Force | Statement | Evidence |
|---|---|---|

## Changes to ## Key Messages That Resonate
| Message | Change | Evidence |
|---|---|---|

## Changes to ## Competitor Positioning
| Competitor | Their Position | Our Differentiation | Change | Evidence |
|---|---|---|---|---|

## Competitor-observed Anxiety / Habit — intel only, targets no segment section
| Competitor | Force | Statement | Source |
|---|---|---|---|

## Additions to ## Ad Platform Recommendations
| Channel finding | Recommendation | Evidence |
|---|---|---|
```

Six sections, each with an explicit apply target:

| # | Section | Apply target | Rule |
|---|---------|---------------|------|
| 1 | Additions to Core Jobs | Segment file's `## Core Jobs` table | Imp/Freq/Sat/GAP/Priority read `UNSCORED`, never a number — the scoring boundary below |
| 2 | Additions to Four Forces | Segment file's Four Forces section (heading varies by product, e.g. `## Four Forces Analysis`) | Eligible only when the evidence describes buyers/users in the category **broadly** (a survey, a category-wide third-party study) — not one competitor's own userbase. Across both live runs this stayed empty; everything found was about a specific competitor's users and routed to section 5 instead. Structural eligibility and evidence quality are two gates, not one: a row needs both, and a third-party category-wide citation that a run itself rates `low` confidence passes only the first. An eligible row is appended under the sub-heading its `Force` value names (Push / Pull / Anxiety / Habit), matching however the target section already organizes them |
| 3 | Changes to Key Messages That Resonate | Segment file's `## Key Messages That Resonate` table | New or contradicted message rows, each with the run's evidence |
| 4 | Changes to Competitor Positioning | Segment file's `## Competitor Positioning` table | New competitors, or a materially changed "their position" cell. Column labels vary per product (e.g. "Our Differentiation" vs a generic "Our Differentiation") — match by position and meaning, not literal string |
| 5 | Competitor-observed Anxiety / Habit — intel only | **None. Never written into the segment file, on apply or otherwise** | Forces observed about a *competitor's own* users from third-party sources — e.g. "wishlists public by default" from an investigative article, "app deleted all my lists" from an App Store review. Read-only intelligence for whoever next writes an interview guide. Structurally cannot collide with section 2: distinct heading, explicit no-target statement |
| 6 | Additions to Ad Platform Recommendations | Segment file's `## Ad Platform Recommendations` section (prose/bullets, not a table, in the one segment file that exists today) | Channel-level findings (organic saturation, comparison-page traps) a marketer acts on directly. Applying converts each table row into a bolded bullet appended under the closest matching sub-heading in the target section (`**Primary**:` / `**Secondary**:` / `**Budget allocation**:` in the segment file); a row matching no sub-heading becomes its own new bullet at the end of the section. **Not consumed by `/generate-ads`** — that command and `ad-generation-methodology` read only sections 1-4 above. This section stays human-facing on purpose; say so, don't leave it implicit |

If a section's apply-target heading is entirely **absent** from the segment file
— not merely differently labeled — apply skips that section, records the skip
inline in the patch file (e.g. `target section not found in file — apply
skipped`), and never fabricates a new heading to make room for it.

### Column mapping (load-bearing)

The patch tables above and the tables they apply into do **not** have the same
shape — different column counts, different labels. Apply must translate, and the
translation is specified here rather than left to whoever runs it. Verified
against the one live segment file, `product/research/segments/<segment>.md`:

| Patch section | Target table today | Mapping |
|---|---|---|
| 1 → `## Core Jobs` (`:18`) | `Job \| Importance \| Frequency \| Satisfaction \| GAP \| Priority` — 6 cols, no evidence column | `Job statement`→`Job`; `Imp`/`Freq`/`Sat`→`Importance`/`Frequency`/`Satisfaction`, all written `UNSCORED`; `GAP`/`Priority`→`—`. **`Evidence` is not written into the segment file** — the target has nowhere to put it |
| 3 → `## Key Messages That Resonate` (`:105`) | `Message \| Resonance \| Source` — no overlap with the patch past `Message` | `Message`→`Message`; `Evidence`→`Source` (the target's own evidence column); `Resonance`→`UNSCORED`, for the same reason Imp/Freq/Sat are — resonance is measured on **our** audience, from testimonials and ad tests, and a competitor's site cannot supply it. `Change` is not written |
| 4 → `## Competitor Positioning` (`:117`) | `Competitor \| Their Position \| Our Differentiation` — 3 cols | `Competitor`→col 1; `Their Position`→col 2; `Our Differentiation`→col 3 **by position, not by label** (products label it differently). `Change` is not written; neither is `Evidence` — the target has no evidence column, exactly as with Core Jobs, and the patch file keeps the record |

The general rule behind those three rows: a column that exists only in the patch
is either an **apply instruction** (`Change` — tells apply what to do) or an
**audit record** (`Evidence` — why the row was proposed). Neither is written into
the segment file unless the target has a column meaning the same thing, as Key
Messages' `Source` does. The patch file keeps the full record either way, so
evidence is never lost — it just does not always travel.

A target table whose columns differ from the mapping above is out of scope: apply
records the mismatch in the patch file and skips the section, exactly as for an
absent heading. Only one segment file exists today, so any further mapping would
be written blind.

### Status and same-day patches

`Status` starts `proposed`; it flips to `applied` or `rejected` only after the
operator responds to the apply offer, recorded in this same file.

**No same-day patch is ever overwritten.** A second patch for the same segment on
one date is written `YYYY-MM-DD_[segment-slug]_2.md`, a third `_3`, and so on.
The contracts hold two opposite same-day conventions and Part D must say which it
inherits: run-files overwrite (Part B) because a run-file is re-derivable
synthesis; snapshots never do (Part C) because payloads are the thing being kept.
A patch is the snapshot case and then some — it carries operator decisions
(`Status`, and the per-row dispositions below) that no re-run can reconstruct.
Overwriting one would destroy a human answer, which is the failure this whole
contract is built to avoid. The pending-patch sweep runs first regardless, so the
common same-day path is: the sweep re-offers the still-`proposed` patch, the
operator resolves it, and only genuinely new material becomes `_2`.

### Apply semantics (data integrity)

For sections 1, 3, 4 and 6 — rows keyed to an existing entity — apply matches an
existing row by its key and **overwrites** that row in place; it never appends a
duplicate row for an entity already listed. A patch whose `Status` is already
`applied` is **never re-offered and never re-applied** by a later `/watch` run,
including a same-day re-run.

The key differs per section, and each needs a stated matching rule — a free-text
key with no rule is how a "never duplicate" invariant gets violated silently:

| Section | Key | Match rule |
|---|---|---|
| 4 — Competitor Positioning | Competitor name | Same slug-transform identity rule as `C-NNN` matching, so "GiftList" and "Gift List" resolve to one row |
| 1 — Core Jobs | Job statement | Normalized-string equality (case, surrounding whitespace and trailing punctuation ignored). A competitor-derived job is usually genuinely new, so **append is the expected outcome** — overwrite fires only on an exact restatement |
| 2 — Four Forces | Statement | Normalized-string equality, same normalization. Section 2 is not exempt from the invariant just because it stayed empty across both live runs: a category-wide study cited on two consecutive runs would otherwise be appended twice |
| 3 — Key Messages | Message | Normalized-string equality, same normalization as above |
| 6 — Ad Platform Recommendations | Channel finding | Normalized-string equality on the channel finding text |

**Near-duplicates are never auto-merged.** If a proposed row does not match by the
rule above but is plainly about the same entity as an existing row (same
competitor named differently, a reworded version of an existing message), apply
does not guess: it appends nothing, leaves the existing row alone, and surfaces
the pair to the operator in the apply diff as a judgment call. Silently merging
two rows that a rule could not match is a worse failure than showing the operator
two rows.

**A flagged row must not be stranded by the `applied` flip.** `Status` is
per-patch, and an `applied` patch is never re-offered — so a row flagged as a
near-duplicate and then left unresolved would be lost for good: never written,
and carried by a patch that can never come back. Therefore `Status` flips to
`applied` only once **every** flagged row has a recorded disposition, written
per-row in the patch file as `resolved: merged into [row]` / `resolved: added as
new row` / `resolved: dropped — [reason]`. While any flagged row is undecided the
patch stays `proposed` and is re-offered on the next run by the pending-patch
sweep at Step 9.5 of `/watch`. Per-patch status is enough precisely because it
cannot advance past an open question.

### The scoring boundary (load-bearing)

`Importance`, `Frequency` and `Satisfaction` are measurements of **our** users,
produced by interviews — not properties of a competitor's website. A
competitor-derived Core Job enters section 1 as `UNSCORED` and must never receive
agent-invented numbers. Since `/generate-ads` keeps only HIGH and CRITICAL AJTBD Priority jobs, an
unscored job stays inert until a human or a real interview scores it. Both live runs
honored this without being reminded — encouraging, but n=2 is not proof the risk
is structurally gone, so the rule stays exactly as strict.

**Every row in every section (1-6) carries an Evidence/Source cell** naming the
competitor and where the claim came from. A row with an empty evidence cell is
not written.
