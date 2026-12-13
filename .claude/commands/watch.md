---
description: Competitor analysis for product and marketing decisions - resolves the product profile, reads prior state, fans out one watcher per confirmed competitor, and writes snapshots, per-competitor state files, a derived index and one run-file carrying what changed since the last run
disable-model-invocation: true
allowed-tools: Agent, Task, Read, Write, Edit, Glob, Grep, Bash, WebSearch, AskUserQuestion
argument-hint: [product] [--add name | --only name]
---

# Watch — Competitor Analysis

One run = one product = one analysis file. Methodology (scenario extraction,
materiality, the four risk classes, the source and ToS playbook, the anti-bias
floor) lives in the `competitive-monitoring` skill. File contracts live in
`doc-templates`, one file per consumer; each step names the one it needs, and
that Read is MANDATORY before writing the artifact. Those files are normative
for every rule about state; this command is the thin launcher and the
procedure. Where the two appear to disagree, the contract wins.

**Manual only.** No scheduler in any form — no cron, no `/loop`, no
`/schedule`, no hooks. The operator decides when a run happens, and depth beats
run cost as a direct consequence.

**Output language.** Set by `output_language` in `.poweragents/config.json`
(default `en`); the rule is the state contract's "Language rule".

## Step 1: Parse the arguments

`$ARGUMENTS` is the product name, optionally followed by one flag. No argument →
print `Usage: /watch [product] [--add name | --only name]`, plus the product
slugs already present under `product/competitors/` if the directory exists, then
STOP.

| Flag | Effect |
|------|--------|
| none | Full run — discovery, fan-out over every dispatchable competitor, full run-file |
| `--only [name]` | One competitor, already tracked. Exactly ONE dispatch, no discovery, partial run-file |
| `--add [name]` | One competitor, new or previously dropped. Register plus ONE dispatch, no discovery, partial run-file |

Both flags at once → print the usage line and STOP: they answer the same
question two different ways, and guessing which one was meant writes the wrong
file. `--add` needs no separate discovery confirmation — the operator typing the
name **is** the confirmation Step 5 exists to obtain.

## Step 2: Resolve the slug, guard against collisions

Slug transform: lowercase, every run of non-alphanumeric characters becomes a
single hyphen, leading and trailing hyphens trimmed.

`ls product/competitors/` for the existing slug directories. The directory not
existing means zero existing slugs — that is the first run for any product, not
an error. Then:

| Case | Action |
|------|--------|
| Derived slug matches an existing directory | That is the product. Continue |
| No match, and no other slug exists | New product. Continue |
| No match, but other slugs exist | Show the existing list and ask (AskUserQuestion) whether this is a new product or one of them — BEFORE any `mkdir` or `Write` |

Two folders for one product under different spellings splits its history
permanently, and nothing later detects it. The listing is the only evidence
available, so ask rather than assume.

## Step 3: Resolve the profile

`product/competitors/[slug]/PRODUCT.md` exists → Read it, **including its
`## Source Traps` section**, and go to Step 5. Missing → Step 4.

Source Traps are the category's known-compromised sources. Carry the rows
forward untouched: they are injected verbatim into every dispatch brief at
Step 7, and a run that discovers a new trap appends a row at Step 8. A profile
with no such section yet is normal — the section appears the first time a run
finds something.

## Step 4: Draft the profile, then gap-fill (first run only)

1. Grep for the product name across `product/research/segments/`,
   `product/marketing/campaigns/` and `product/prd/`. Fill every field those
   artifacts resolve and record what was found in `sources`. **Record how old
   each artifact is and say so in chat.** A prior competitive analysis sitting
   in the repo is a seed list, not a current picture.
   Treat any competitor set older than a few months as names to re-verify, never
   as the set to analyse.
2. Show the draft, then ask **at most 4** questions — only for fields still
   empty after the search. Defaults, in priority order: one-line
   positioning/USP · target segment (path to a segment file, or free text) ·
   category and search keywords · known competitors, explicitly including dead
   and pivoted ones.
3. Write `PRODUCT.md` per `doc-templates`,
   `references/competitor-watch-state.md`, Part A. All eight frontmatter keys
   non-empty; `created` and `last_confirmed` = today.

Later runs never re-ask any of this — the file is the SSOT. Nothing expires
`last_confirmed`; reconfirm by hand when positioning changes.

## Step 5: Competitor discovery

**`--only` and `--add` skip this step entirely** — the competitor is already
named, and a run never silently starts tracking a name it merely happened to
find. Go to Step 6.

WebSearch from `category` plus `positioning`. Search explicitly for **dead and
pivoted** players as their own query, not as an afterthought — survivors cannot
tell us which scenarios failed to monetize.

Present each candidate with its evidence and status. Write into the Competitors
table ONLY the entries the operator confirms, one by one. An unconfirmed
candidate stays in the transcript and never becomes a row.

Zero results, or a failed search, does not stop the run: continue with the seed
list already in `PRODUCT.md` and say so in chat.

Three things to settle here rather than downstream:

- **Non-consumption is not a competitor.** Seed lists from segment files mix
  real products with Habit-force alternatives ("notes app", "just ask them").
  A web-research agent cannot analyse those. Exclude them from the fan-out by
  default, note in the Competitors table that they live in the segment file as
  forces, and do not spend a gap-fill question asking about it.
- **Carry source hazards into the fan-out.** The category's known-compromised
  sources live in the `## Source Traps` table of `PRODUCT.md`, read at Step 3
  and injected verbatim at Step 7, not re-derived from memory. If discovery
  reveals a hazard the table does not yet carry — for example "best X of [year]"
  listicles self-published by a ranked vendor with affiliate links — name it
  here and append it to the table at Step 8. The agent cannot infer from its own results that the
  whole layer is interested.
- **If no dead or pivoted competitor gets confirmed, the run has a survivorship
  hole.** Say so in chat at this step and record it in the run-file's blind
  spots. A set of survivors only is still a legitimate run; silently presenting
  it as complete is not.

## Step 6: Read prior state

Before any dispatch, read what earlier runs left behind. Nothing is written in
this step.

1. `Glob product/competitors/[slug]/C-*.md` and read the frontmatter of each.
   None found → this is the first stateful run and every competitor is a
   baseline. That is a normal state, not an error.
2. For each C-file, find that competitor's most recent
   `snapshots/[competitor-slug]/*.json`. That payload — and only that one — is
   what this run's delta compares against. Histories diverge per competitor by
   design, so there is no single "last run" date to compare everything to.
   **"Most recent" means the last entry of the sorted filename list, not the
   newest date** — a competitor can hold `YYYY-MM-DD.json` and `YYYY-MM-DD_2.json`
   for the same day, and matching on the date picks the older of the two. Read the
   file whole; an excerpt compared against a full payload reports its own missing
   text as the competitor's new behaviour. Both rules, and the substring trap that
   goes with them, are in `competitive-monitoring`, §6.
3. Resolve the flag against what you have just read:
   - `--only [name]` — match the name against the `competitor` frontmatter value
     of every C-file, using the Step 2 slug transform. No match → list the
     tracked names and STOP without dispatching anything.
   - `--add [name]` — match the same way, across **all** statuses, `dead` and
     `unknown` included. A match means this competitor is already tracked:
     reactivate that file at Step 8 and keep its ID. Never mint a second file
     for a name that already has one — that forks its Changelog and leaves two
     files claiming to be the SSOT of one competitor. No match → it is genuinely
     new and takes the next free ID at Step 8.
4. Flag every C-file whose competitor no longer has a row in the `PRODUCT.md`
   Competitors table. That row is hand-editable and can vanish between runs. The
   orphan drops out of this run's fan-out and flips to `status: unknown` at
   Step 8, and it stays in `INDEX.md` either way.

**What gets dispatched is decided by the `PRODUCT.md` Competitors table, not by
`status`**: every competitor with a row, dead and pivoted included, and none
without one.

ID allocation, the status vocabulary, the reactivation rule and the orphan rule
are specified in full in `doc-templates`, `references/competitor-watch-state.md`,
Part C. Read it rather than reconstructing the rules from this list.

## Step 7: Fan-out

ONE `competitor-watcher` per dispatchable competitor, **all invocations in a
SINGLE message** — one agent type per fan-out, per the cache discipline in CLAUDE.md, and
these dispatches are the expensive part of the run. With `--only` or `--add`
this is a single dispatch with the same prompt and the same contract.

```
Agent:
  subagent_type: competitor-watcher
  prompt: |
    Research ONE competitor from public sources and return raw JSON per your
    output contract. Follow your monitoring methodology: flow is observation,
    the job card is inference, three weaknesses minimum, Anxiety and Habit only
    from third-party sources, no invented Importance/Frequency/Satisfaction
    numbers, every claim carries a source and a date.

    Compromised sources in this category — do not treat any of these as
    evidence, and say so if a finding rests on one:
    [the PRODUCT.md Source Traps rows, verbatim — "none recorded" if the
    section is absent or empty]

    Our product: [product] — [positioning] — [category]
    Our target segment: [target_segment from PRODUCT.md]
    Competitor: [name]
    Status hint: [active | dead | pivoted | unknown]
```

The Source Traps rows go into **every** brief, not a subset. A trap known to the
orchestrator but withheld from one agent is a hole in exactly one competitor's
evidence, and nothing downstream will show which one it was.

A dead or pivoted competitor gets the identical prompt and the identical
contract. A status-only stub coming back is a failed dispatch — re-dispatch it
once with the gap named, then record the gap in the run-file. Only the accepted
payload is snapshotted; a failed stub is never written to `snapshots/`.

## Step 8: Synthesize, compute the delta, write once

The subagents returned data; the orchestrator writes the prose exactly once.
Six writes, in this order — each one depends on the state the previous left.
Before the run-file, Read `doc-templates`, `references/competitor-watch-report.md`.

1. **Snapshots.** One `snapshots/[competitor-slug]/YYYY-MM-DD.json` per
   dispatched competitor, holding that payload verbatim. A snapshot for today
   already exists → write `YYYY-MM-DD_2.json`. Never overwrite one: payloads are
   the only record of what a past run actually saw.
2. **The delta, per competitor**, against that competitor's own prior snapshot
   from Step 6. Layer 1 then Layer 2, per `competitive-monitoring`, §6. Count
   what each layer threw away, separately, and keep both counts even when they
   are 0. No prior snapshot for a competitor → its row reads
   "baseline, no state".
3. **C-files.** Bump `last_checked` for every dispatched competitor, changed or
   not. Rewrite `## Current state` from the new payload, and append one
   `## Changelog` row per surviving delta row with its materiality tag. A
   competitor with no existing C-file takes the next free ID — but only after
   the slug match of Part C finds nothing, which applies on every path and not
   only to `--add`; several new competitors in one run take consecutive IDs in
   write order. A reactivation reuses its existing file and ID. An orphan from
   Step 6 flips to `status: unknown` and takes the Changelog row specified in
   Part C, written once on the transition and not repeated each run it stays
   absent.
   **A competitor reached through `--add` also gets its row written into the
   `PRODUCT.md` Competitors table**, `Added` = today for a genuinely new one.
   Skip this and the next run reads the C-file just created as an orphan and
   freezes it — `--add` undoing itself one run later.
4. **`INDEX.md`.** Regenerate from C-file frontmatter — every file, one row,
   sorted by ID, dead and pivoted retained. Regenerate it whole; never patch it
   in place and never hand-edit it, or it stops matching the files it claims to
   summarize.
5. **The run-file.** A full run writes `runs/YYYY-MM-DD.md` and overwrites
   today's file. `--only` and `--add` write
   `runs/YYYY-MM-DD_[competitor-slug].md`, which never overwrites a full run and
   is never overwritten by one. The delta section from step 2 goes above the
   seven sections; a partial's header date is its own competitor's
   prior-snapshot date, not the product's last full run.
6. **Newly found source traps.** A hazard this run found that `PRODUCT.md` does
   not already list → append one dated row to its `## Source Traps` table.
   Append only; an existing row is never rewritten.

Non-negotiable on the run-file: three to five Product Moves, each tagged parity-noise
or differentiation with `Act` defaulting to "do nothing, log it"; three or more
weaknesses per competitor; **all five job-card fields for every competitor**;
every date and number sourced inline; all four risk classes non-empty; the
why-we-might-be-wrong section non-empty. Any of these thin means the run is not
finished, not that the section is unnecessary.

The report file's **Fill rules** apply in full: check job cards field by field,
not by counting headings, and write both discard lines even when the count is 0.

## Step 9: Evaluator check

ONE `evaluator` on the written run-file. Stable prefix, variable tail.

```
Agent:
  subagent_type: evaluator
  prompt: |
    Verify this work against its spec. Follow your verification methodology
    and return raw JSON per the Evaluator Output Contract.

    Pass POINTERS to artifacts (paths + line ranges), not your classification
    of them. Any label the evaluator needs for scope enters as a claim to
    verify ("logged as X — confirm against the file"), never as a background fact.

    Lens: discovery (anti-bias focus - is why-we-might-be-wrong substantive
    rather than decorative, does every competitor carry three real weaknesses,
    is each finding sourced, is any move justified by the competitor's own
    marketing alone)
    Spec: run-file and state contracts in
    `**/skills/doc-templates/references/competitor-watch-report.md` and
    `**/skills/doc-templates/references/competitor-watch-state.md` (Glob them: project `.claude/` first, then `~/.claude/`, then wherever the plugin installed it; none found → say so)
    Subject: competitor analysis run for [product], logged as complete
    Changes: the run-file plus the state written this run under
    product/competitors/[slug]/ — run-file, C-*.md, INDEX.md, snapshots/
```

FIX → correct the run-file and re-dispatch; round count comes from
**When to Stop Re-Verifying** in the `verification` skill, not from a fixed
number. Escalate to the operator when a finding has no known fix.
BLOCKED → report and stop; do not present an unsound analysis as a finished run.

Record in the run-file which row of **When to Stop Re-Verifying** ended the
loop, plus any `nits` as one short list — otherwise a run that stopped because
it was only finding its own corrections reads identically to one that stopped
because there was nothing left to find.

## Step 9.5: Segment patch (marketing handoff)

**Gate:** Step 9's loop ended _sound_ — on a PROCEED round, or on the third row
of **When to Stop Re-Verifying** (no `high` left, every remaining `medium`
fix-introduced, though the verdict reads FIX). BLOCKED, or still open on a `high`
or pre-existing `medium` → no sweep, no patch written or offered.

**Trigger:** past the gate, Read `competitive-monitoring`,
`references/segment-patch.md`, when `patches/` holds a `proposed` patch or this
run produces one (`target_segment` names an existing file and the run found
something on positioning, messages, jobs or channels). Neither → write nothing.

## Step 10: Chat output

Five lines maximum: verdict, competitor count and what changed since the last
run (including "nothing changed" and both discard counts when that is the
answer), the sharpest finding, the run-file path **plus this run's patch
outcome**, and the handoffs worth taking — `/hypothesis new` for something
to test, `/create-prd` for something to build, `/generate-ads` when the
marketing delta is real. The file is the report; do not restate it in chat.

This run's own write decision is exactly one of three, folded into the
run-file-path line rather than added as a sixth:

| Branch | Say |
|--------|-----|
| (a) A patch was written | Its path, and whether it was applied, rejected, or left proposed |
| (b) `target_segment` did not resolve to an existing file | That, in a few words, and `/research-segment` as the way to get one |
| (c) A segment file exists but nothing this run was patchable | Say it — "nothing patchable this run" or equivalent. No file, clean exit |

A quiet run states (c) rather than staying silent, for the same reason both
discard counts are always written: an absent line and a "nothing found" line are
different claims, and only one of them is evidence the step ran.

## When NOT to use

- Deciding a roadmap directly. Public artifacts are a weak evidence layer, so
  the output goes into a hypothesis or a PRD, not into a commitment.
- Sales enablement. Battlecards need a real sales team's win/loss data.
- Anything on a schedule. If it needs to be automatic, it is out of scope here.
