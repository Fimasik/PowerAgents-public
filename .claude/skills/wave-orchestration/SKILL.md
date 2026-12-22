---
name: wave-orchestration
description: Use when the user wants to run several PRDs in parallel sessions, asks for wave status, what is running, stalled or blocked, what landed, or for the owner questions of executor sessions. Explains the model-free wave controller tools/pa/wave.py - its config, commands, state directory and event journal - and when to run it instead of driving sessions by hand.
---

# Wave orchestration

`tools/pa/wave.py` runs the PRD queue with zero model tokens. Each `tick` launches every eligible `ready` PRD in its own worktree and session, detects landed PRDs, cleans up after them and collects their `## Closure` into an inbox. A model-driven control thread did the same for about 450× the cost, so never reproduce the controller's work in a session: run the script and read its output.

When the user asks about wave status in any thread, run `python3 tools/pa/wave.py brief` and show it. The owner's page (start, check, pause, stop, cost): `docs/wave-runbook.md`; the owner's command: `/wave`.

## When to use
- Several independent `ready` PRDs and the owner wants them built in parallel → `tick` (on a schedule or by hand).
- "What is running / stuck / waiting?" → `brief` (`status` for one row per PRD). "What landed?" → `inbox --new`. "What do the sessions ask?" → `questions`.
- One PRD should not start yet → `hold <id>`; later `release <id>`.
- Not for a single PRD in the current session — execute it directly.

## Commands
| Command | Effect |
|---------|--------|
| `python3 tools/pa/wave.py tick` | land, stall-check, escalate, launch; silent unless something changed |
| `python3 tools/pa/wave.py tick --dry-run` | print what would launch; changes nothing |
| `python3 tools/pa/wave.py status` | id, class, state: `shipped`, `running`, `review`, `STALLED`, `NEEDS HUMAN`, `eligible`, `blocked: needs N`, `blocked: touch N`, `held`, `taken`, `owned: NAME` |
| `python3 tools/pa/wave.py brief [--new]` | one screen, ≤ 25 lines: attention, running, next, blocked, held, landed, questions, spend; `--new`: only changes, nothing when none |
| `python3 tools/pa/wave.py schedule install [--every 120] \| remove \| status` | scheduled `tick`: `bb` script automation (whole minutes), else launchd, else cron; reinstalling replaces; env `PA_SCHEDULE_ADAPTER` forces one |
| `python3 tools/pa/wave.py inbox [--new]` | Closure of landed PRDs; `--new` marks them read |
| `python3 tools/pa/wave.py route <id>` | `model effort profile verify` and what decided each |
| `python3 tools/pa/wave.py relaunch <id> [--escalate] [--accept-prd-changes]` | fresh session on the same worktree and branch for a session that is no longer running; `--accept-prd-changes` (`trace: local`) makes the live PRD the gate's spec (re-snapshot, diff in the event log) after a NEEDS HUMAN for a PRD edited since launch |
| `python3 tools/pa/wave.py questions` | lines under `## Questions for the owner` of running and landed PRDs |
| `python3 tools/pa/wave.py hold <id>` / `release <id>` | keep a PRD from launching / allow it again; `release --all` lifts the hold after a weekly limit |
| `python3 tools/pa/usage.py window` / `sessions` / `session <id> --resume-cost` / `by-prd` / `by-command` / `limits` | spend from session transcripts (`--json`, `--projects-dir`) |
| `python3 tools/pa/wave.py attach` / `detach` | record `$BB_THREAD_ID` as the control thread / forget it; with `notify: parent` new sessions are its children and `bb` reports their final answers |
| `python3 tools/pa/wave.py events [--tail N]` | the raw journal |
| `python3 tools/pa/wave.py profile-check [--profile NAME] [--model sonnet]` | prompt tokens of the first request with and without a profile (two paid one-line requests) |
| `python3 tools/pa/wave.py branch start [NAME]` | personal target `day/<date>` from `promote.to`, written to `.poweragents/config.local.json` only |
| `python3 tools/pa/wave.py promote --all` / `--prd N…` | the target branch, or the tagged commits of chosen PRDs, to `promote.to` (fast-forward or pull request) |
| `python3 tools/pa/wave.py claim <id>` | mark a PRD as taken (`claim.strategy` `git` or `command`); `tick` does it before each launch |

Team work, the day branch, `promote` and `claim` in full: `references/team-flow.md`.

Exit code 2 means the repo has no `.poweragents/config.json`.

## One pipeline, routed by the task
There are no modes to choose. A PRD carries `class`, `type`, `risk`; `tools/pa/routing.json` turns them into the rest.
1. Specification: a strong model, in the owner's authoring session (`/create-prd`).
2. Implementation: model and effort by `class`, adjusted by `type`; Sonnet is the floor. The class also names the session's profile (below).
3. Verification by `risk`: `checks` (the PRD's checks, no model; the executor lands itself) or `evaluator` (the executor stops at `review`; the controller's gate — mechanical, then an evaluator session — lands it).

Override one PRD with `model:` / `effort:` in its frontmatter (`xhigh` included); override a project with a partial `routing` object of the same shape in the config. `route <id>` shows the result.

Escalation: a session that ends its turn (`idle`) without landing and with red `prd.py verify` (the target branch's checks, run in its worktree) is relaunched once, one `ladder` step up. A `failed` or `gone` session, green checks, a held PRD, a tier outside the ladder, the top of the ladder and any second stall stay `STALLED` for the owner.

A model switch needs a fresh session, an effort change does not.

## Profiles
`tools/pa/profiles/<name>.json` is written to `<worktree>/.claude/settings.local.json` before every launch and relaunch, on top of the main checkout's file (`allow` kept, `deny` united, `env`: profile wins). First request in this repo, 2026-12-08, 55k tokens without a profile (measured with connectors off, 2026-12-08; `lean` and `minimal` leave claude.ai connectors on):

- `minimal` (class S, 16k): what `lean` turns off plus the Skill tool; the session learns of skills only from the prompt's file list.
- `lean` (M, L, 26k): off are `Artifact`, `Workflow`, `ScheduleWakeup`, `AskUserQuestion`, `ReportFindings`, `Agent` and the advisor.
- `full` (X): off are only `Artifact`, `Workflow`, `ScheduleWakeup`.

All three deny bulk `git add`, force push, `reset --hard` and hook skipping; `ff` landing also denies any push. Never deny `ToolSearch`: deferred tools then load in full (+6k).
A project adds rules with config `profile_extra: {deny: [...], env: {...}}`. A tracked settings file, unreadable settings or a skill found nowhere refuses the launch (`note`, then `held`).
Rejected: `--setting-sources project,local` (4k less, but drops the owner's hooks and permissions).

## Budget and limits
Spend is read from the session transcripts by `tools/pa/usage.py` (prices: `tools/pa/prices.json`, dated; an unknown model is flagged `unpriced`).
- Config `budget {window_usd, weekly_usd, reserve_pct, per_prd_usd}`: `tick` launches nothing while the 5-hour spend is ≥ `window_usd × (1 − reserve_pct/100)` (same for `weekly_usd` over 7 days); one `budget_hold` event per window; `status` prints spend / budget; `per_prd_usd` is reported (and passed to `claude -p` by launcher `cli`). No `budget` key → no gate. Default 50 is provisional: research §1.6 saw hits at $55–148, but `usage.py limits` on 2026-12-08 also showed hits at $43–44; calibrate with it (window spend at each real hit).
- A spend cap such as `--max-budget-usd` is not a stop: it makes a session finish in fewer turns.
- Limit: a stalled session whose newest transcript (`cwd` = its worktree) ends with a limit message → `limit_hit` with `reset_at`; nothing launches or relaunches before it. A weekly (non-5-hour) limit → `held_all` until `release --all`.
- After the reset, one PRD per tick (`recovered`, `how: resume | fresh`): context ≤ `recovery.resume_max_context` (60000, provisional — calibrate on real `recovered` events) → continue the same session; larger → a fresh session (`relaunched`). Launcher `bb` retries a limit-stopped turn itself (`auto_retry`): a small session gets nothing, a large one is archived at `limit_hit`, before the reset. A launcher without retry gets `resume` ("The usage limit has reset…").
- `relaunch <id>` of a session idle longer than `recovery.cache_ttl_s` (3600) applies the same rule.
- Interactive sessions: before continuing a session idle for more than an hour run `python3 tools/pa/usage.py session <id> --resume-cost`. If the cold cost is above the fresh-start cost, write a handoff (what is done, what is next, which files) to the PRD or a note and start a new session.

## Eligibility (computed every tick, never stored)
No usage limit pending and no budget hold. Status `ready` on the target branch; no `owner:` other than the git user, no lost claim; every id in `needs` is `shipped` there; no launched-and-not-landed PRD shares a `touch` path (equal, or a directory prefix; `shared_paths` never block); not held; fewer than `max_running` running; free disk ≥ `min_free_gb`. Ascending id. PRDs below `legacy_below` (config, default 0; legacy format) are never launched.

## Lifecycle
1. Launch: `git worktree add <worktree.dir>/<id> -b prd/<id>-<slug> <target>`, copy `worktree.copy`, run `worktree.setup`, render `tools/pa/templates/executor-prompt.md`, write the profile, spawn the session, append `launched`.
2. Review gate (landing `review` or `pr`, one PRD per tick): an idle executor with status `review` on its branch and a clean worktree at that head (else a fix round that needs no commit) → mechanical checks and the evidence pack in a throwaway `<id>-check` checkout of the head (red → findings resumed into the session, `fix_round`) → evaluator session in a detached `<id>-review` worktree (profile `review`), verdict file `.pa-reviews/<id>.json` inside it → `PROCEED` (only for the head it saw, on a clean worktree): the controller sets `shipped` and lands (`ff`: `merge --ff-only`; `pr`: CI green, then merge or label); `FIX`: a fix round; `BLOCKED`, more than `max_fix_rounds` or two missing verdicts → `NEEDS HUMAN` (inbox entry, nothing merged; `relaunch` starts over).
3. Landed: a commit whose subject ends with `(PRD-<id>)` is on the target (mode `pr`: `origin/<target>` after `git fetch`) and the PRD is `shipped` there. Once the session is no longer running: Closure → inbox, archive the session, `git worktree remove` (never forced), delete the merged branch, run `cleanup.commands`; append `landed`, `cleaned`.
4. Stalled: the session is idle, failed or gone without landing → one `stalled` event, `STALLED` in status; automatic relaunches are the escalation above and the limit recovery (Budget and limits).

## Check safety
`prd.py verify` does not run a PRD check that matches its denylist (prd-template, Checks block) and is not approved: the check is `BLOCKED`, exit 3. The controller never treats that as red: at the review gate, after a rebase and on auto-escalation the PRD becomes `NEEDS HUMAN` (no fix round, no reviewer, no relaunch up the ladder); `promote` stops with the reason. The owner reads the command and, if it is fine, approves it in a terminal — `python3 tools/pa/prd.py approve-check <prd>` (by sha256 into `<git common dir>/pa-approved-checks.json`, shared by every worktree) — then `relaunch <id>`. An edited command needs a new approval. Checks cannot write that file or `.git/`, and every check is gated before any runs. The TTY rule stops accidental approval and an agent's plain CLI call, not a determined process (a pty can answer); an agent that can write to the git common dir could forge the file. This is a denylist against accidents, not a sandbox. Stated limits (not inspected; they pass unless another rule blocks them): interpreter code (`python3 -c`, a python heredoc, `node -e`, `perl -e`); `docker`; `tar -C` and `unzip -d` targets; `make` and `npm run` targets; the contents of a trusted tracked in-repo script; simple brace lists `{a,b}` (each alternative is checked, nothing more); installers and wrappers beyond the listed ones; shell text crafted to differ from the gate's parse (functions called later, CDPATH, an option-looking word a program reads as a path).

## Config — `.poweragents/config.json`
Example: `tools/pa/config.example.json`; `.poweragents/config.local.json` of the main checkout (git-ignored, personal) goes on top. Keys: `prd_dir`, `landing {mode: ff | pr, target, auto_merge, max_fix_rounds}`, `promote {to, mode}`, `claim {strategy: none | git | command, command}` (unset: `git` in mode `pr` with an `origin`, else `none`), `forge` (`gh` or `fake`, `tools/pa/forge.py`), `launcher` (`bb`, `cli` or `fake`; env `PA_LAUNCHER` overrides), `notify` (`parent` or `none`), `schedule {every_s}`, `max_running`, `min_free_gb`, `routing` (partial override of `tools/pa/routing.json`; PRD frontmatter `model`/`effort` win), `models` (default empty: family names go through as they are and Claude Code runs its newest version of the family; an entry pins a family to one model id), `checks {build, test, lint, blast}`, `shared_paths`, `worktree {dir, copy, setup}`, `cleanup {commands}` (`{worktree}` is substituted), `permission_mode`, `executor_rules` (a skill name, default `prd-execution`, or a file path), `skill_roots` (extra skill directories), `profile_extra`, `budget`, `recovery {resume_max_context, cache_ttl_s}`, `legacy_below` (ids below it are never launched and `prd.py lint --since` starts there; default 0), `trace` (`local` | `visible`; absent = `visible`) and `public` (absent = `false`) — `tools/pa/trace.py`: in `local` PRDs live only in the main checkout's working tree, the framework files are copied into each worktree and no shipped or claim commit is made (`claim.strategy git` falls back to `none`); the gate runs the launch snapshot `<state>/snapshots/<id>.md`, a live risk, class, type, touch or checks change is NEEDS HUMAN and the review pack ends with the live PRD's full diff against it; `public` drops the `(PRD-N)` tag; a PRD's commits are found by the tag or the journal `<git common dir>/pa-trace/journal.jsonl` (the controller writes it after each landing and promote). Env `PA_PROJECTS_DIR` overrides `~/.claude/projects`. A skill name (also in PRD `skills:`) is looked up in the repo, `skill_roots`, `~/.claude/skills/<name>`, `~/.claude/skills/*/<name>`, `$CLAUDE_PLUGIN_ROOT/.claude/skills`.

## State — `<git common dir>/pa-waves/` (never committed)
- `events.jsonl` — append-only, the only runtime source of truth: `ts`, `prd`, `event` ∈ launched | relaunched | landed | cleaned | stalled | held | released | note | limit_hit | recovered | budget_hold | held_all | released_all | review_started | review_verdict | fix_round | needs_human | promoted | claimed | claim_lost (`prd` 0 = the whole wave), plus payload (`session`, `class`, `type`, `risk`, `model`, `effort`, `worktree`, `branch`, `reason`; `relaunched` adds `from`, `to`, `old_session`). Corrupt lines are skipped with a warning.
- `lock/` — one tick at a time; stale after 10 minutes.
- `inbox/<id>.md`, `prompts/<id>.md` (`<id>-review.md`), `verify/<id>.md`, `control`; `reviews/` (evidence packs, `<id>.log`, `<id>.ci`); `fake.jsonl`, `fake-state.json`, `forge.json` for the test launcher and forge.
- `last-tick` (its time: when `tick` last ran), `brief-cursor.json`, `schedule/` (`tick.sh`, `tick.log`), `cli/<session>.{meta,pid,json,err}`.

## Launcher `cli`
For a machine without `bb`: `claude -p` detached in the worktree, `--session-id` per session, `--resume` to continue, `budget.per_prd_usd` as `--max-budget-usd`. State: process alive → `running`; an error or unreadable result → `failed` (the reason is on the `stalled` event); else `idle`. No `archive`, no retry of its own.

## Before the first real tick
Run `tick --dry-run`. A PRD already being built by hand outside the controller still reads `ready` on the target — `hold` it first, or the tick starts a second session for it.
