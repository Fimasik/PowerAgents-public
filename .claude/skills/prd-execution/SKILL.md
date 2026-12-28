---
name: prd-execution
description: Use when executing a PRD from product/prd (a wave session, /ship, or the user says "execute/ship PRD N" / «выполни PRD»). Holds the one execution contour every session follows - red checks, tests first, implementation with checkpoint commits, a bounded mechanical loop, one self-review of the diff, closure in the PRD and landing by fast-forward - with the token rules and the never-list.
---

# PRD execution

One session executes exactly one PRD, in its own worktree on its own branch. `<prd>` is the PRD path, `N` its id, `<base>` the branch you started from (the landing target, `main` by default). The PRD is the spec and the handoff: whatever a later session needs goes into it or into a commit.

## Trace modes

`python3 tools/pa/trace.py info` (once, in step 1) gives `trace` and `public`. A worktree of a `trace: local` project may have no `tools/pa/` (it is excluded): call every tool through the main checkout, `<main checkout>/tools/pa/…` (first line of `git worktree list`). No `trace.py` there either: read `<main checkout>/.poweragents/config.json` — no file, or no `trace` and `public` keys, means `visible` and not public; stop and ask only when it says `trace: local` or `public: true`.

- `trace: local` — the PRD lives only in the main checkout, at the absolute path the prompt names, outside git. Edit it in place there; it is never `git add`-ed and never committed. Every "commit the PRD" below is skipped, and `shipped` is set after the merge, not before.
- `public: true` — no commit subject, branch name or pull-request text names a PRD: wherever this skill says `(PRD-N)`, use what `python3 tools/pa/trace.py tag N` prints (nothing when public).
- Every mode: after the final rebase, `python3 tools/pa/trace.py record --prd N --range <rebase base>..HEAD` (step 9, item 3) — the journal (outside the work tree) is how the controller and `promote` find untagged work; replay finds work by the tag alone and needs `trace: visible`.

If `tools/pa/prd.py` does not exist in this repository, or the PRD has no ```json block holding `{"checks": [...]}` (old format), use the PRD's own checks instead wherever this skill says `prd.py verify`: its `Verify with` commands or Verification Manifest rows, run one by one. Without `prd.py`, edit the `status:` line by hand.

## 1. Read

This skill, the PRD in full, the files in its `touch` list and its Context section; run `trace.py info` (Trace modes). Line numbers in a PRD may have drifted: find by name (`grep -n`), then read the range.

Do not read the queue, other PRDs (only a section your PRD points to), shared plans or research reports the PRD does not name.

## 2. Preconditions

```bash
python3 tools/pa/prd.py lint <prd>          # skip for an old-format PRD
python3 tools/pa/prd.py verify <prd> --red --skip-guards
```

- Expected: every `new` check red. Guards (often the full test suite) are skipped here and proven by the final run; the base they guard was verified when it landed.
- Let the red run finish before the first commit: the pre-commit hook runs the same suite, and two runs side by side starve each other. A red run cut short is a deviation to note in the Closure.
- A file named in Context that does not exist: add a dated note `[YYYY-MM-DD: …]` to the PRD with the reading you take; stop only if no safe default exists.
- A `new` check already green: note it in the PRD and continue.
- Stage a new script that a check runs (`git add <file>`) before `verify`: an untracked existing script makes the check BLOCKED, a missing one a plain FAIL.
- `claim.strategy` is `git` in the config: the controller has already set `building` and `owner:` on the target — keep the owner as it is (step 3 skips the status change).
- Open Questions with a default: take the default. Without one: pick the simplest reversible option and record it as a dated note. Stop and ask only when the next action cannot be undone.

## 3. Start

`python3 tools/pa/prd.py status <prd> building`; commit the PRD (`trace: local`: no commit). Already `building` (a resumed session or a rerun): skip the status change and continue from `## Progress`.

Every commit of the run ends its subject with `(PRD-N)` (`public`: no tag; the journal links the work) — the wave controller and `promote` find a PRD's work by that tag or the journal; the replay tool by the tag only (`trace: visible`). `git add` by file name only.

## 4. Tests first

If the PRD has a `## Tests first` section: write what it names, run it, and commit the failing tests as `test: … (PRD-N)` before any implementation. Method: `.claude/skills/dev-workflow/references/tdd-methodology.md` (read only if the PRD asks for real unit tests and you need it).

After that commit, a change to those tests needs a dated note in the PRD saying why. Weakening a test to make it pass is not a fix.

## 5. Implement

Work in steps. After each finished step: commit, then rewrite `## Progress` in the PRD (≤ 5 lines: done / in work / next) and commit it with the step or right after (`trace: local`: the PRD is edited in place, never committed).

`## Progress` and the commits are the only handoff a later session gets after a limit stop: keep `git status` clean between steps. A session cannot write anything after the usage limit is hit, so `## Progress` is rewritten after every finished step, not at the end.

## 6. Mechanical loop

Green means all of:

- `python3 tools/pa/prd.py verify <prd>` (no `--red`);
- every non-empty command under `checks` in `.poweragents/config.json` (build, test, lint), if that file exists.

At most 5 rounds of fix → re-run. Between rounds run only the check that failed; the full set once before the final commit. Still red after 5 rounds: stop, commit the work in progress, and say exactly what is red.

## 7. Self-review

Read `git diff <base>` once and fix what it shows: stray edits, files outside `touch`, debug output, stale references to what you renamed or removed (`grep` for them).

No reviewer agents, no `/code-review`, no advisor (class X PRDs excepted), no web search or docs lookups unless the PRD says so.

## 8. Closure

Artifact names: every file you write under the `cleanup.keep_dirs` (default `product/{review,sessions,runbooks,plans,think,UAT,ai_tasks}`) is named `<YYYY-MM-DD>_PRD-NNN_<what>.<ext>` (NNN in 3 digits), or lies in a folder so named. A command that names its report by a slug (`/pizdej`'s `YYYY-MM-DD_[slug]-pizdej.md`) gets `PRD-NNN_<what>` as the slug. Before the final commit run `python3 tools/pa/cleanup.py names --prd N` and rename until it exits 0.

Append to the PRD:

- `## Closure` — ≤ 8 lines: what is done and what proved it (check ids, test counts); what is not done; deviations from the PRD; manual steps (≤ 4).
- `## Questions for the owner` — only if needed: ≤ 3 lines, each with the default you took. No questions → no section.

Status: `review` when your landing branch (step 9: the prompt's value, else its fallback) is `review` or `pr` — do not land it; if review findings arrive later, set `building`, fix them, commit with the `trace.py tag N` suffix, set `review` again and stop. Otherwise (`self`) the status stays `building` here: `shipped` is set in step 9 right before the merge (`trace: local`: right after it), because a shipped PRD is frozen and its status cannot move back. Under `/ship`, GATE 2 is the review, so its Commit Phase sets `shipped`. Whoever lands a `review` PRD sets `shipped`.

The final commit subject ends with `(PRD-N)` (`public`: no tag). `trace: local`: the Closure goes into the main-checkout PRD file, not into a commit.

## 9. Landing

Read `landing` from `.poweragents/config.json`; absent → mode `ff`, target `main`. The wave prompt names the branch to follow (`self`, `review` or `pr`) and the target; it wins over the config (a personal day branch lives in the git-ignored `config.local.json`). Without a prompt value: `pr` when `landing.mode` is `pr`, else `review` for `risk: medium` or `high`, else `self`.

No separate main checkout, or no target branch exists (a single clone, a replay) — skip the rest of this step:

- No target and the PRD is at status `review`: stop, keep `review`, do not set `shipped`; the answer says "not landed (no target, waiting for review)".
- Otherwise: set `shipped`, commit; the answer says "not landed (no target)".

Rebase first, in every branch:

1. `git rebase <target>` (`pr`: `git fetch origin`, then `git rebase origin/<target>`). A conflict in a file under `shared_paths` in the config: keep both sides' additions. Any other conflict: resolve it only inside your `touch` list; otherwise `git rebase --abort`, stop and say so.
2. The rebase pulled code → repeat contour step 6 (mechanical loop).
3. `python3 tools/pa/trace.py record --prd N --range <rebase base>..HEAD` (every mode and branch): `<target>..HEAD`, in `pr` `origin/<target>..HEAD`. It refuses commits already on the target.

**`self`** (low risk, mode `ff`) — the executor lands:

4. The main checkout (first line of `git worktree list`) must have `<target>` checked out (`git -C <main checkout> branch --show-current`); otherwise stop and say "not landed".
5. `python3 tools/pa/prd.py status <prd> shipped`; commit `docs(prd): ship` + the `trace.py tag N` suffix. `trace: local`: skip this step.
6. Repeat the item 3 record (idempotent: a re-rebase or the ship commit made new shas), then `git -C <main checkout> merge --ff-only <your branch>`. `trace: local`: after it succeeds, `python3 tools/pa/prd.py status <prd> shipped` on the main-checkout file.
7. Refused because the target moved: rebase again, repeat contour step 6 (mechanical loop), retry once. Refused again, or refused for uncommitted files in the main checkout: touch nothing there, stop and say "not landed — the branch carries `shipped` and lands by `merge --ff-only` alone".

**`review`** (medium and high risk, mode `ff`) — stop with the branch rebased, checks green, status `review` and the final commit made. The wave controller runs the mechanical gate and an evaluator session, then sets `shipped` and lands; its findings arrive in this session as a fix round (step 8).

**`pr`** (mode `pr`, any risk) — `git push -u origin <your branch>`, then `python3 tools/pa/forge.py open-pr --prd <prd> --base <target>` (title ends with `(PRD-N)`, body = your Closure; `public`: neither); stop at status `review`. Never merge the pull request: the controller merges it after CI (and, for medium and high risk, the reviewer's PROCEED). Findings or red CI arrive as a fix round: fix, push again (never forced), stop at `review`.

After landing or stopping at `review`: `python3 tools/pa/cleanup.py builds` in the worktree removes your build output (`cleanup.build_paths`).

Never push outside `pr`. Do not remove the worktree or the branch — cleanup belongs to the controller or the push-time hook.

## 10. Answer

≤ 4 lines: the final commit hash; all checks green or which are not; landed, not landed (why), or waiting for review.

## Token rules

- Pipe command output through `tail` or `grep`; show only what decides the next action.
- Read files by range after `grep -n`; never re-read a file you already read.
- The full check set once before the final commit (and again only if a rebase pulled code).
- PRD additions stay short: notes ≤ 2 lines, no reports of what you looked at.

## Never

- `git add -A`, `git add .`, `git add -u`.
- `--force`, `reset --hard`, `--no-verify`, the two-argument `git rebase A B` from the main checkout.
- Any change under `~/.claude/`.
- Editing files outside the `touch` list and the PRD itself.
- Editing another PRD, the queue or `CLAUDE.md` unless it is in `touch`.
- Deleting worktrees or branches.
