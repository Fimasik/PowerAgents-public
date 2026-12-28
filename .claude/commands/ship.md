---
description: "Ship features, fix bugs — full autonomous development pipeline with quality gates"
disable-model-invocation: true
allowed-tools: Agent, Task, SendMessage, Read, Write, Edit, Bash, Glob, Grep, Skill, TaskCreate, TaskUpdate, TaskList, TaskGet
argument-hint: "[PRD path | bug description | bug list .md] [--no-worktree] [--quick] [--auto]"
---

# /ship — Interactive launcher of the `prd-execution` contour

```
Input → Read & pre-check (steps 1–2) → GATE 1 → Branch/Worktree → prd-execution steps 3–7 → Quality → GATE 2 → Commit
```

The execution contour (red checks → tests first → implement with checkpoints → mechanical loop → self-review) lives in the `prd-execution` skill, shared with wave sessions. `/ship` adds GATE 1, the quality phase, GATE 2 and the merge. Plugins: `code-review` (review), `commit-commands` (commit), `feature-dev` (fix-mode diagnosis); if missing: review → skip to the evaluator, diagnosis → `Explore` agent.

## Input Parsing

| Input `$ARGUMENTS` | Mode |
|--------------------|------|
| Path to PRD `.md` in `product/prd/` | **FEATURE** |
| Path to `.md` with bullet/checkbox bug list | **BATCH FIX** |
| Text description of a bug | **QUICK FIX** |
| Text description of a feature (no PRD) | Stop: tell the user to run `/create-prd` first |

## Flags

| Flag | Effect |
|------|--------|
| `--no-worktree` | No worktree: work on a branch `ship/[slug]` in the current checkout (see Branch / Worktree Setup) |
| `--quick` | Minimal quality pass (code-review low effort + evaluator only) |
| `--auto` | Skip GATE 2 (GATE 1 always requires approval) |

## Output & Cache Discipline (applies to every dispatch)

1. **Subagents return data, not documents** — findings as compact structured lists/JSON; the orchestrator writes prose once. No restating passed checks.
2. **No echo** — agents reference `file:line`, never quote file contents back.
3. **Stable prompt prefixes** — fixed instruction block first, variable parts (diff, subject) last; prefer one agent type per fan-out, per the cache discipline in CLAUDE.md.
4. **PRD context**: full PRD (path + line range) for verification (evaluator, GATE 2). Fix agents get the PRD path + 3–5 key decisions; the file is in the worktree — they `Read` it if needed.

## Phase 0: Setup

Worktree session detection: `[ "$(pwd)" != "$(git worktree list --porcelain | head -1 | sed 's/worktree //')" ]` → already in a worktree (e.g. `claude --worktree`): no new worktree or branch, never nest; commits stay on the worktree branch, user runs `/merge` separately.

No worktree or branch is created yet — everything before GATE 1 is read-only, the PRD included. Create `TaskCreate: "Ship: [goal]"` plus one task per phase below.

## FEATURE Mode

### Phase 1: Read and pre-check (read-only)

Load the `prd-execution` skill and run its steps 1–2 (read; `prd.py lint` + `verify --red --skip-guards`), inline in this session. Write nothing yet: dated notes that step 2 or the fallback below would add are collected, shown at GATE 1 and written into the PRD as the first act of Phase 2.

**Old-format PRD** (no `touch` list, no Context section, or no checks JSON block): dispatch ONE `Explore` agent (`model: sonnet`, `effort: low`) for the files to touch, existing patterns to reuse and the PRD references that do not resolve — returned as a compact list; it becomes a dated note `[YYYY-MM-DD: touch / context from Explore]`. Its checks are its `Verify with` / Verification Manifest rows, run one by one (the skill's old-format fallback). This is not a stop.

### GATE 1: Plan Approval (BLOCKING)

Present what the PRD already holds: touched files (`touch`), tests to be written first (`## Tests first`), number of checks and how many are red now, class and risk, the dated notes collected in Phase 1, branch name — and, if the PRD is untracked or modified and not ignored, that it will be committed by name on the current branch before branching (part of this approval). An ignored PRD (`git check-ignore -q "$PRD"` succeeds: `trace: local` in `python3 "$MAIN_REPO/tools/pa/trace.py" info`, or the user's own rule) is never committed. In a `trace: local` project the tools live only in the main checkout: call every `tools/pa/…` of this command as `"$MAIN_REPO/tools/pa/…"`. **User must approve before any code is written.** On approval → Branch / Worktree Setup below.

### Phase 2: Execute

On `$SHIP_BRANCH` (or the worktree session's branch), never on `$ORIGINAL_BRANCH`: write the Phase 1 notes into the PRD, then follow the `prd-execution` skill, steps 3–7, inline (status `building` → tests first → implement with checkpoints → mechanical loop → self-review of `git diff $ORIGINAL_BRANCH...HEAD`). Its per-step commits are work-in-progress commits on that branch. Its steps 8–10 (Closure, status, landing) move to the Commit Phase, after Phase 3 and GATE 2 — GATE 2 is the review, so `/ship` sets `shipped` there, right before the merge.

### Phase 3: Quality

**Step 1:**
- `Skill(code-review:code-review)` — native review of the diff (effort: high; `--quick` → low). Findings as a list with severity.
- `Skill(security-review)` — ONLY if the change touches auth, user input, or external data. Return STATUS + findings.

**Step 2 — auto-fix** HIGH/CRITICAL findings (max 3 iterations), re-run a quick review pass on the fixes. Still HIGH/CRITICAL after 3 → **STOP and report**; do not enter GATE 2 with an open critical finding.

The re-review must look at what the fix *touched*, not only the line the finding pointed at — an auto-fix that satisfies a review comment can break a caller it never mentions. Grep the callers of anything the fix changed (`grep-all-callers` discipline). This is the code form of the same failure the `verification` skill records for prose: a fix is unverified content, and mechanical green says nothing about whether it is sound.

**Step 3 — check the Compliance Map mechanically, then the evidence pack and ONE `evaluator` (`/pizdej` Step 2–3).**

The Compliance Map is the `prd.py verify <prd>` output (old-format PRD: the results of its `Verify with` rows) plus `git diff --stat $ORIGINAL_BRANCH...HEAD`. Its rows are mechanical claims, so they are the orchestrator's job, not the evaluator's: every check has a PASS line (or `MANUAL` with its manual step), and every touched file is in the PRD's `touch` list or explained in a dated note. A row that does not check out is a finding before any agent runs.

Then follow `/pizdej` Step 2–3: build the evidence pack with `tools/pa/evidence.py pack --prd <PRD> --base $ORIGINAL_BRANCH` (the work is committed on the branch, so the base is explicit); the risk rule there decides whether the verdict is mechanical, otherwise dispatch ONE `evaluator` with the pack path and the call budget for the PRD's class, exactly as Step 3 shows (delivery lens). The pack is script output — check results with exit codes, the diff stat, the capped diff, the blast radius — not the generator's account: hand over the pack, never your reading of the map or a summary of how the work meets the spec. A generator's framing replaces the evaluator's independent derivation, and the review then answers "is this account consistent?" instead of "does the work meet the spec?"; the evaluator reads the pack only after deriving its checks from the spec. Verdict drives GATE 2 — no percentage thresholds.

**A PROCEED here is not a substitute for an independent `/pizdej`.** This evaluator has seen the generator's framing; an independent one has not — a seeded review answers "is this account consistent?", not "does the work meet the spec?". Offer `/pizdej` at GATE 2 for anything whose cost of being wrong exceeds one more review pass.

### GATE 2: Result Approval

```markdown
## /ship: Result — [goal]
| Check | Result |
|-------|--------|
| Build / Tests / Lint / prd.py verify | PASS or exit lines |
| Code review | N findings (M fixed, K open) |
| Security | PASS/WARN/FAIL or skipped (why) |
| Evaluator | PROCEED / FIX / BLOCKED + top findings |
Changes: file table. Open items listed explicitly.
```

Options: `Enter` → commit; `fix [what]` → fix + re-evaluate (continue the same evaluator per `/pizdej` Step 5: rebuilt pack, fresh budget); `stop` → abort (branch and worktree preserved, PRD stays `building`; `$ORIGINAL_BRANCH` holds at most the PRD commit approved at GATE 1; `--no-worktree`: `git switch "$ORIGINAL_BRANCH"`). How many `fix` rounds this takes is read off the findings — see **When to Stop Re-Verifying** in the `verification` skill — with the operator initiating each round. `--auto` skips this gate only when evaluator = PROCEED.

## QUICK FIX Mode

1. **Diagnose** (read-only): `feature-dev:code-explorer` — trace the actual error path, root cause with evidence, minimal fix approach. No assumptions.
2. **GATE 1**: bug / root cause / affected files / proposed fix → approve.
3. **Branch / Worktree Setup** → **Fix**: `general-purpose` (`model: sonnet`, `effort: medium`) with `dev-workflow` (`references/systematic-debugging.md`): root cause not symptoms, minimal scope, then build+tests.
4. **Mechanical Loop** → **Quality** with `--quick` (code-review low + evaluator).

## BATCH FIX Mode

1. Parse bug list; per-bug quick diagnosis (`feature-dev:code-explorer`, parallel).
2. Group by file overlap: no overlap → parallel; conflicts → `isolation: "worktree"`.
3. **GATE 1**: table (bug / files / execution group) → approve → Branch / Worktree Setup.
4. Dispatch ALL non-conflicting fixes in a SINGLE message — `general-purpose` (`model: sonnet`, `effort: medium`) + `dev-workflow` (`references/systematic-debugging.md`), one per bug. Conflicting bugs with `isolation: "worktree"`, then merge the branches one at a time and resolve conflicts in the merging session.
5. Mechanical Loop → Quality (one combined evaluator pass).

**Mechanical Loop (fix modes; binary, no scores):** build / test / lint — the `checks` commands in `.poweragents/config.json` if present, else the project's own. Fix inline when trivial, `general-purpose` (`model: sonnet`, `effort: medium`) otherwise; max 5 rounds. Still failing after 5 → **STOP and report the errors to the user**; do not enter Quality.

## Branch / Worktree Setup (after GATE 1, before any modification)

```bash
# Capture ALL FOUR vars now — the Commit Phase depends on them.
ORIGINAL_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
MAIN_REPO="$(git worktree list --porcelain | head -1 | sed 's/worktree //')"
SHIP_BRANCH="ship/[slug]"
WORKTREE_PATH=".claude/worktrees/ship-$(date +%s)"
# FEATURE, PRD untracked/modified, `git check-ignore -q "$PRD"` fails (trace visible): git add -- "$PRD" && git commit -m "docs(prd): ready$TAG" -- "$PRD"   # TAG="$(python3 tools/pa/trace.py tag N | sed 's/^/ /')"
git worktree add "$WORKTREE_PATH" -b "$SHIP_BRANCH"   # ALWAYS new; never reuse existing
ls "$WORKTREE_PATH"   # verify or STOP
```

Worktree session: skip all of this except `ORIGINAL_BRANCH` = the branch `/merge` lands into (`landing.target` in `.poweragents/config.json`, else `main`). `--no-worktree`: capture the vars, commit the PRD as above, then `git switch -c "$SHIP_BRANCH"` in place instead of `git worktree add` (in the main checkout this holds it on `$SHIP_BRANCH` until the Commit Phase — no wave landings meanwhile). Otherwise all downstream reads/edits/dispatches use `$WORKTREE_PATH`; copy the PRD's `## References` `product/` paths that are not tracked into it (`mkdir -p` + `cp`) — those copies are read-only, never synced back; `trace: local`: also copy `$MAIN_REPO/CLAUDE.local.md` and `.claude/rules/poweragents.md` if present (excluded, so a new worktree lacks them). The PRD itself is tracked and edited only on `$SHIP_BRANCH`; an ignored PRD (`git check-ignore -q`; every PRD of a `trace: local` project) is never committed — edit `$MAIN_REPO/<prd>` in place.

## Commit Phase (on GATE 2 approval)

1. FEATURE: `prd-execution` step 8 — `## Closure` (+ `## Questions for the owner` if needed), status stays `building`. Then `git add [explicit file list]` — NEVER `git add -A` / `git add .`
2. `Skill(commit-commands:commit)` for the conventional message; FEATURE subjects end with the output of `python3 tools/pa/trace.py tag N` — `(PRD-N)`, or nothing when the project is `public`.
3. **Worktree session** → commit on current branch; FEATURE: set `shipped` (below; gitignored PRD: give the user its command to run after `/merge`); run `python3 "$MAIN_REPO"/tools/pa/cleanup.py builds` in it (your build output); tell user to run `/merge`. Done.
   **Set `shipped`** (FEATURE, last commit before the merge): `python3 tools/pa/prd.py status "$PRD" shipped && git commit -m "docs(prd): ship$TAG" -- "$PRD"`. A shipped PRD is frozen, so a merge refused after it is reported "not landed — the branch carries `shipped` and lands by `merge --ff-only` alone".
   **Ignored PRD** (`git check-ignore -q`; instead of the line above, in every path): set `shipped` only after the merge succeeded, with no commit — `python3 tools/pa/prd.py status "$MAIN_REPO/<prd>" shipped`. A refused merge leaves it at `building`.
4. **`--no-worktree` branch** → set `shipped` (step 3; an ignored PRD after the merge), then `git switch "$ORIGINAL_BRANCH" && git merge --ff-only "$SHIP_BRANCH"`, `trace.py record` as below and `python3 "$MAIN_REPO"/tools/pa/cleanup.py builds`. **/ship-created worktree** → rebase, set `shipped`, merge:

```bash
cd "$WORKTREE_PATH" && git rebase "$ORIGINAL_BRANCH"
# conflicts: resolve from session context + `git rebase --continue`; irresolvable → abort + report
# FEATURE, tracked PRD: set `shipped` here (step 3)
BEFORE="$(git -C "$MAIN_REPO" rev-parse HEAD)"
cd "$MAIN_REPO" && git merge --ff-only "$SHIP_BRANCH"
# if target moved: re-rebase in worktree, retry ff-only once
# FEATURE, ignored PRD: set `shipped` here, after the merge succeeded (step 3)
python3 "$MAIN_REPO/tools/pa/trace.py" record --prd N --range "$BEFORE..HEAD" --src ship --landed   # FEATURE
python3 "$MAIN_REPO"/tools/pa/cleanup.py builds --worktree "$WORKTREE_PATH"   # your build output (cleanup.build_paths)
```

**NEVER use the two-argument `git rebase A B` form from the main repo** — it checks out B, collides with the active worktree, and corrupts worktree tracking. **DO NOT remove the worktree or branch here.** Cleanup happens at PUSH time with the manual procedure in the `using-git-worktrees` skill → "Safe Cleanup Procedure" (the default): copy untracked artifacts (`product/{review,sessions,runbooks,plans,think,UAT,ai_tasks}`) to the main repo, then `git worktree remove` (blocks on modified tracked files) and delete the merged branch. Optional: the same steps as a push-time hook, installed from `scripts/hooks/`. `git worktree remove` silently deletes untracked files in gitignored paths — this caused real data loss; never `rm -rf`, never skip the artifact copy.

5. Report: commit hash, merged-into branch, worktree preserved at path, cleanup instructions (one line each). PR alternative: `git push -u origin [SHIP_BRANCH]` → `gh pr create` (before any cleanup).

## Model Routing

What model and effort a PRD calls for: `tools/pa/routing.json` (`python3 tools/pa/wave.py route <id>`). `/ship` runs in the current session and does not switch it; a subagent's model is named at its dispatch above or in its agent frontmatter.
