# Segment patch — procedure (`/watch` Step 9.5)

Read only after the Step 9.5 gate in `/watch` has passed. The run-file is prose
for a human. This step is the one path from a run into `/generate-ads`: what the
run found about positioning, messages, jobs and channels, written as a proposed
patch to the segment file that command reads. The patch contract — all six
sections, the column mapping, the apply semantics — is Part D, in
`doc-templates`, `references/competitor-watch-patch.md`. Read it rather than
reconstructing the rules from this procedure.

A segment-file edit must never rest on analysis the evaluator has called
unsound. It must equally not be blocked by the exit the stop table calls done
without printing the word PROCEED — that is the ordinary ending for any run that
had something to correct, and gating on the literal string would skip the sweep
on exactly those runs.

## 1. The apply offer — the procedure, used twice below

For one patch: compute the exact change it would make to the segment file,
**show that diff**, then ask (AskUserQuestion) whether to apply it. The diff
comes before the question, never after — an operator approving an unshown edit
is approving a description of it. Near-duplicate rows Part D says not to
auto-merge surface here as their own judgment call, alongside the diff.

| Answer | Effect |
|--------|--------|
| Apply | Edit the segment file per Part D's column mapping and matching rules, then set `Status: applied` — but only once every flagged row carries a recorded disposition; while one is undecided the patch stays `proposed` |
| Decline | `Status: rejected`. The segment file is not touched |
| No answer this session | Stays `Status: proposed`. The sweep in 2 brings it back next run |

Until an apply lands, the segment file is byte-identical to what it was before
the run.

## 2. Sweep the pending patches — every one resolved before anything new is written

`Glob product/competitors/[slug]/patches/*.md` and offer every patch whose
`Status` is still `proposed` by the procedure in 1, **oldest filename first** —
sort the results by filename, not by the order `Glob` returns them, which is
modification time and would re-offer them in the wrong order once a patch is
edited.

**The whole sweep finishes before step 3 begins.** This run's patch is neither
written nor offered until every pending one has an outcome. Write first and a
same-day second patch lands on disk while its predecessor is still unanswered,
and the operator meets the pair newest-first — the one ordering the oldest-first
rule exists to prevent.

**The entry condition for the sweep is a sound Step 9 exit — either of the two
endings the Step 9.5 gate in `/watch` names — and nothing else.** It does not
depend on `target_segment` resolving, and it does not depend on this run
producing patchable material. A run that finds nothing new still sweeps; otherwise a pending patch would be stranded by exactly the quiet run
that gives the operator time to look at it. This is the mechanism Part D's
"a flagged row is never stranded" rule depends on — without it, an undecided row
has nothing to bring it back.

A patch re-offered and again left undecided stays `proposed` and returns next
run. There is no attempt limit and no expiry: a patch silently ageing out is the
same data loss the rule exists to prevent. `rejected` and `applied` patches are
never swept.

Carry every swept patch's outcome — path plus disposition — into Step 10.

## 3. Decide whether this run writes a patch at all

| Case | Action |
|------|--------|
| `target_segment` resolves to a file that exists, and the run produced patchable material | Write the patch. Continue to 4 |
| `target_segment` empty, or naming a file not on disk | Write nothing. No error — Step 10 branch (b) |
| Segment file exists, but nothing this run is patchable | Write nothing. No error — Step 10 branch (c) |

`target_segment` is the `PRODUCT.md` field; its rule is in Part A,
`doc-templates`, `references/competitor-watch-state.md`. Both no-write cases are ordinary outcomes, not failures — the sweep in
2 has already run and reported either way.

## 4. Write this run's patch, then offer it

`product/competitors/[slug]/patches/YYYY-MM-DD_[segment-slug].md`, per Part D.
A patch for this segment already exists for today → `_2`, then `_3`; **never
overwrite one**, it carries operator decisions no re-run can reconstruct.
`Status: proposed`. Every row in every section carries its evidence cell, and a
competitor-derived Core Job enters `UNSCORED` — no invented Imp/Freq/Sat.

Then offer it by the procedure in 1 — the last patch offered this run, after
every swept one.

## 5. Report the outcomes in Step 10

**Patches the sweep resolved are reported too, on Step 10's run-file-path
line, whichever branch applies.** The sweep runs independently of the write decision, so a run
that lands on (b) or (c) can still have applied or rejected an older patch — and
that decision changed a segment file. Reporting only the write decision would
lose it precisely on the quiet run the sweep exists to serve. More than one
patch with an outcome this run → list each path and disposition on that line,
briefly; a patch left `proposed` counts as an outcome and is named too.
