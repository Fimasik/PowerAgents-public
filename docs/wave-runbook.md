# Wave runbook

The owner's page: how to start, check, pause and stop the PRD queue. A script
(`tools/pa/wave.py`) runs the queue; no model is involved in running it.
Details of config, routing and state: the `wave-orchestration` skill.

## 1. Before the first run

- New project path: `/init` → `/pa-init` → `/create-prd` → `/wave start`. `/pa-init` writes
  `.poweragents/config.json` with the detected checks, copies `tools/pa/` with a version stamp
  and inventories the project's skills; `/pa-init --check` reports drift later.
  Without it: copy `tools/pa/config.example.json` to `.poweragents/config.json`.
- Look before you start: `python3 tools/pa/wave.py tick --dry-run` prints what a start would take.
- A PRD you are already building by hand still reads `ready`: `/wave hold N` it first,
  or the start takes it and launches a second session for it.

## 2. Start a pool

Nothing launches by itself. Open a thread in the repository and type `/wave start`, or tell
a session "you are the control thread" (it runs `python3 tools/pa/wave.py start` itself, since
`/wave` is yours to type, then reports the pool's progress).

- The start takes the PRDs that are `ready` at that moment: that set is the **pool**. A member
  whose `needs` or `touch` waits for another starts later; a PRD made ready afterwards waits
  for the next start. `/wave start` again while a pool runs adds what is ready now.
- That thread is the **control thread**: sessions report their final answer to it.
  `python3 tools/pa/wave.py status` shows which thread it is and the pool.
- The start installs the schedule: a tick every 2 minutes, by a `bb` automation, else launchd,
  else cron. Check it with `python3 tools/pa/wave.py schedule status` (adapter and last tick).
  Another period while a pool runs: `python3 tools/pa/wave.py schedule install --every 300`
  (a later `/wave start` keeps it). A schedule with no pool removes itself at its next tick.
- When nothing of the pool is left to do (all landed, or stalled, held, needing you), and no
  landed PRD still waits for its session to end before its worktree and branch are cleaned
  up, the controller sends one "pool done" message to the control thread, naming each PRD and why,
  then removes the schedule and waits for your next `/wave start`.
- `/wave attach` alone only records the thread; it starts nothing. `/wave detach` during a
  pool stops it: nothing more launches, running work lands, then the pool ends.
- After a pool ended (or a hard stop): `/wave relaunch N` from the control thread reopens a
  pool for N (outside bb add `--control NAME`); `/wave release N` only allows N again, it
  launches with your next `/wave start`. A stalled session you revived by answering in its
  thread is landed after your next `/wave start`.

## 3. During the day

- `/wave` — one screen: running, stalled, next, blocked, landed, questions, spend.
- `python3 tools/pa/wave.py brief --new` — only what changed since you last asked this way.
- `python3 tools/pa/wave.py inbox --new` — the full Closure of landed PRDs; marks them read.
- Questions for the owner: answer by editing the PRD, or reply in the executor's thread.
- `/wave hold N` keeps a PRD from launching; `/wave release N` allows it again.
  A hold does not stop a session that already runs — stop that one in its thread.

## 4. What the control thread is not for

Writing PRDs, reviewing code, long conversations: its context is re-read on every report
from a session. Do those in another thread. Any thread may run `/wave` to look.

## 5. Adding work

Put a new PRD with `status: ready` on the target branch, then `/wave start`: it joins the
running pool, or starts a new one. There is nothing else to register. `needs:` and `touch:`
decide when it may start.

## 6. Stalls, limits, NEEDS HUMAN

| On the screen | Meaning | What to do |
|---------------|---------|------------|
| `RUNNING` | a session is working | nothing |
| `NEXT` | will launch when a slot, disk and budget allow | nothing |
| `BLOCKED` | waits for a `needs` PRD, or shares a `touch` path with a running one | nothing |
| `STALLED … /wave relaunch N` | the session stopped without landing | read its last answer, then `/wave relaunch N` |
| `STALLED … usage limit` | stopped by the 5-hour limit | nothing: it resumes after the reset |
| `LIMIT` / `BUDGET` | launches wait for the reset, or for the budget window | nothing, or raise `budget` in the config |
| `NEEDS HUMAN … review` | a medium- or high-risk PRD sits at status `review` and the controller's gate (mechanical checks, then an evaluator session) has not landed it | read the gate's verdict and review its branch, then `git merge --ff-only` it |
| `NEEDS HUMAN … after a relaunch` | the second stop of the same PRD | read the session; fix the PRD, or `/wave relaunch N --escalate` |
| `NEEDS HUMAN … fix, then release` | the launch itself failed | fix what the line names, then `/wave release N` |
| `NEEDS HUMAN … weekly limit` | everything is held | `/wave release --all` when the limit is over |
| `HELD` | you held it | `/wave release N` |

Silent for too long? `schedule status` shows the last tick. Output of scheduled ticks:
`bb automation runs <id> --project <project id>`, or `.git/pa-waves/schedule/tick.log`
under launchd and cron.

## 7. Stop and resume

`/wave stop` launches nothing more. The schedule keeps ticking until the running work has
landed (or stalled), then the pool ends as above. `/wave stop --hard` stops every running
session now, marks each of those PRDs NEEDS HUMAN (`hard stop`, never relaunched by itself),
removes the schedule and forgets the control thread; worktrees and branches stay for you.
Neither waits for a tick in progress: the tick sees the stop before its next launch, and
after `--hard` it spawns, resumes and lands nothing more, even mid-step; a session it
started as the stop came in is stopped and marked the same way. If a
schedule could not be removed, the stop says so and `status` keeps saying it until
`python3 tools/pa/wave.py schedule remove`.
State survives in the repository's git directory (`.git/pa-waves/`), so `/wave start` in a
new thread takes over.

The schedule uses the `PATH` of the shell that installed it and runs in the main checkout.
After moving tools or the repository: `python3 tools/pa/wave.py schedule remove` (before the
move), then `/wave start`.

### Cleanup

An executor removes its own build output when it finishes (`python3 tools/pa/cleanup.py
builds`, the entries of `cleanup.build_paths`; an entry that reaches outside the worktree
is refused and nothing goes). After a landing the controller copies untracked files under
`cleanup.keep_dirs` into the main checkout without overwriting - a file that differs from
main's file of the same name is saved next to it as `<stem>.PRD-NNN<ext>` (`-2`, `-3` when
that name holds a different file), so no artifact keeps a worktree alive and nothing is
lost - removes the worktree, deletes
the branch only when the target holds it, runs `cleanup.commands` and, with
`cleanup.xcode_derived_data: true`, removes Xcode DerivedData of worktrees that are gone
(`cleanup.py derived-data --repo .`). A PRD that did not land is not cleaned: its worktree
and branch wait for you.

## 8. Cost

A tick spends no tokens. The control thread spends a few hundred tokens per session report
and re-reads its context for it, so keep it short-lived and quiet (`notify: "none"` in the
config turns reports off). Spend of the 5-hour window and the last 7 days:
`python3 tools/pa/usage.py window`; per PRD: `python3 tools/pa/usage.py by-prd`.

## Without bb

Set `"launcher": "cli"` in the config: sessions are detached `claude -p` processes, and the
schedule falls to launchd (macOS) or cron.

- Type `/wave start --control NAME` in a Claude Code session in the repository; NAME stands
  for the control thread. "Pool done" goes to `.git/pa-waves/inbox/pool.md`.
- Reports: `/wave`. Each session's result and errors: `.git/pa-waves/cli/<session>.json`, `.err`.
- `permission_mode` must let a headless session work: nobody can answer a prompt.
- `budget.per_prd_usd` is passed as `--max-budget-usd`, per `claude -p` run.
- Nothing retries a limit by itself; the controller resumes the session after the reset.
