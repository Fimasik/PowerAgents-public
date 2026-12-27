---
description: Hypothesis lifecycle - new (generate + falsifiability gate), ship (link PRD, status to building/testing), validate (evidence-based binary verdict + lesson extraction)
disable-model-invocation: true
allowed-tools: Agent, Task, Read, Write, Edit, Glob, Grep, Bash
argument-hint: new [product] [segment/idea] | ship H-NNN [prd-path] [--live] | validate H-NNN [results | --kill "reason"]
---

# Hypothesis Lifecycle

One hypothesis = one file `product/hypotheses/H-NNN_[slug].md` — the SSOT of
the hypothesis; status lives ONLY in its frontmatter. File contract and INDEX
format: `doc-templates` skill, `references/hypothesis.md` (MANDATORY Read
before writing or editing any H-file). `INDEX.md` is derived — regenerate it
after every status change, never hand-edit it.

## Step 1: Parse subcommand

`$ARGUMENTS`: `new` | `ship` | `validate`. No subcommand → print the INDEX.md
status summary + a one-line usage per subcommand, STOP.

## `new [product] [segment or idea]`

1. **Allocate ID**: `mkdir -p product/hypotheses` on first run. NNN = highest
   existing `H-*.md` number + 1 (first = `H-001`). Scan the MAIN repo's
   `product/hypotheses/` (a worktree copy may be stale); concurrent
   `/hypothesis new` sessions must serialize ID allocation.
2. **Generate** — dispatch ONE generator (stable prefix, variable tail). If the
   input already points at a research file (e.g. `/research-segment` output),
   extract the top hypothesis from it instead of dispatching.

   ```
   Agent:
     subagent_type: general-purpose
     model: sonnet
     effort: medium
     prompt: |
       Before anything else: invoke Skill(research-methodology),
       Skill(ajtbd-methodology) and Skill(doc-templates), then Read the
       research-methodology skill's references/segment-hypotheses.md.

       Generate a hypothesis in its Structured Data Mode. Return structured
       data, not a document: falsifiable statement ("We believe X / we'll learn
       via Y / we're wrong if Z"), evidence basis, `metric`, `success_criteria`,
       `kill_criteria`, `channel`.

       Product / segment or idea: [context]
   ```
3. **Write once**: the orchestrator writes the H-file per the template;
   `status: draft`, `dates.created` = today.
4. **Falsifiability gate** — dispatch ONE `evaluator` (stable prefix, variable
   tail; same discipline as `/pizdej`):

   ```
   Agent:
     subagent_type: evaluator
     prompt: |
       Verify this work against its spec. Follow your verification methodology
       and return raw JSON per the Evaluator Output Contract.

       Lens: discovery (falsifiability focus - metric, success threshold, and
       kill criterion defined BEFORE launch and quoted from the file)
       Spec: frontmatter contract in `**/skills/doc-templates/references/hypothesis.md` (Glob it: project `.claude/` first, then `~/.claude/`, then wherever the plugin installed it; none found → say so)
       Subject: hypothesis [H-NNN] entering the lifecycle
       Changes: product/hypotheses/H-NNN_[slug].md
   ```

   FIX → fix the H-file and re-dispatch; round count comes from
   **When to Stop Re-Verifying** in the `verification` skill, not a fixed
   number. Escalate when a finding has no known fix. BLOCKED → report and stop
   (do not keep an unfalsifiable file).
5. **Regenerate INDEX.md**; chat: ID, statement, metric + kill criterion,
   evaluator verdict, next step (`/create-prd product/hypotheses/H-NNN_[slug].md`
   → then `/hypothesis ship`) — ≤5 lines.

## `ship H-NNN [prd-path] [--live]`

Precondition: status `draft` (or `building` when `--live`). Anything else →
report current status, STOP.

1. **Without `--live`**: no PRD argument → suggest `/create-prd`, STOP.
   Otherwise link the PRD in `## Development Plan`, status → `building`,
   and print the follow-up command: `/ship [prd-path]` — `/hypothesis` never
   runs the dev pipeline inline.
2. **With `--live`** (feature shipped, test running): status → `testing`,
   `dates.shipped` = today, `dates.verdict_due` = today + test window from
   `## Promotion Plan` (default 14 days).
3. **Regenerate INDEX.md**; chat: one-line status change.

## `validate H-NNN [results]`

Parse for the `--kill` flag FIRST — if present, jump straight to **Abandoning**
below (no evidence collection, no evaluator). Otherwise precondition: status
`testing`; any other status → report it, STOP.

1. **Evidence collection**: results = file path (e.g.
   `product/campaign-results/*.md` per `doc-templates`
   `references/campaign-results.md`), pasted metrics, or located from the
   H-file's Promotion Plan. **No evidence found → verdict BLOCKED**: list
   exactly what is missing, status unchanged, STOP. A claim without evidence
   is a guess.
2. **Preliminary verdict (deterministic)**: compare metric actuals against
   `success_criteria` and `kill_criteria` from the H-file frontmatter —
   arithmetic, not judgment: success met → `validated`; kill hit → `killed`;
   otherwise → `invalidated`. Binary — no "partially worked".
3. **Evidence check** — dispatch ONE `evaluator`:

   ```
   Agent:
     subagent_type: evaluator
     prompt: |
       Verify this work against its spec. Follow your verification methodology
       and return raw JSON per the Evaluator Output Contract.

       Lens: discovery (verdict focus - FIRST re-derive from the hypothesis
       statement alone what evidence would validate or falsify it, BEFORE
       reading the recorded success_criteria/kill_criteria; divergence between
       derived and recorded criteria = finding. Then: is the evidence real and
       sufficient, is the actuals-vs-criteria comparison honest, was
       counter-evidence considered)
       Spec: success_criteria + kill_criteria in product/hypotheses/H-NNN_[slug].md
       Subject: preliminary verdict [validated|invalidated|killed] for H-NNN
       Changes: [results file path or inline metrics]
   ```

   PROCEED → verdict stands. FIX → correct the comparison/data and re-dispatch;
   round count comes from
   **When to Stop Re-Verifying** in the `verification` skill, not a fixed
   number. BLOCKED → insufficient evidence: status unchanged, report what is
   missing, STOP. The final hypothesis verdict is ALWAYS the step-2 preliminary
   verdict — the evaluator's PROCEED/FIX/BLOCKED only confirms or challenges
   the comparison; never write it into frontmatter `status`.
4. **Write once**: fill `## Results & Verdict` in the H-file, update
   frontmatter status, regenerate INDEX.md. Render the evaluator JSON into
   `product/review/YYYY-MM-DD_H-NNN-validate.md` (findings-only, `file:line`
   refs, no echoed data, `nits` carried across as one short list, and which row
   of **When to Stop Re-Verifying** ended the loop).
5. **Close the loop**: chat gets verdict + report path (≤5 lines) and the
   offer: `/learn product/review/YYYY-MM-DD_H-NNN-validate.md`.

**Abandoning**: `validate H-NNN --kill "reason"` → no evaluator dispatch;
status → `killed`, Results & Verdict records the reason + date, INDEX
regenerated.

## Status Transitions

```
(none)   → new           → draft
draft    → ship [prd]    → building
building → ship --live   → testing
testing  → validate      → validated | invalidated | killed
any      → validate --kill → killed
```

## When NOT to Use

- Exploratory research without commitment to test → `/research-segment`
- Verifying code or task completion → `/pizdej`
