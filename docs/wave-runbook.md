# Wave runbook

The owner's page: how to start, check, pause and stop the PRD queue. A script
(`tools/pa/wave.py`) runs the queue; no model is involved in running it.
Details of config, routing and state: the `wave-orchestration` skill.

## 1. Before the first run

- New project path: `/init` → `/pa-init` → `/create-prd` → `/wave start`. `/pa-init` writes
  `.poweragents/config.json` with the detected checks, copies `tools/pa/` with a version stamp
  and inventories the project's skills; `/pa-init --check` reports drift later.
  Without it: copy `tools/pa/config.example.json` to `.poweragents/config.json`.
- Look before you start: `python3 tools/pa/wave.py tick --dry-run` prints what would launch.
- A PRD you are already building by hand still reads `ready`: `/wave hold N` it first,
  or the first tick starts a second session for it.

## 2. Start

Open a thread in the repository and type `/wave start`.

That thread is now the **control thread**: sessions report their final answer to it.
`python3 tools/pa/wave.py status` in any terminal shows which thread it is.
It also installs the schedule: a tick every 2 minutes, by a `bb` automation, else launchd,
else cron. Check it with `python3 tools/pa/wave.py schedule status` (adapter and last tick).
Another period: `python3 tools/pa/wave.py schedule install --every 300`.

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

Put a new PRD with `status: ready` on the target branch. The next tick picks it up;
there is nothing else to register. `needs:` and `touch:` decide when it may start.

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

`/wave stop` removes the schedule and forgets the control thread. Running sessions go on,
but nothing is landed, cleaned up or launched until the next start. State survives in the
repository's git directory (`.git/pa-waves/`), so `/wave start` in a new thread takes over.

The schedule uses the `PATH` of the shell that installed it and runs in the main checkout.
After moving tools or the repository: `/wave stop` (before the move), `/wave start`.

## 8. Cost

A tick spends no tokens. The control thread spends a few hundred tokens per session report
and re-reads its context for it, so keep it short-lived and quiet (`notify: "none"` in the
config turns reports off). Spend of the 5-hour window and the last 7 days:
`python3 tools/pa/usage.py window`; per PRD: `python3 tools/pa/usage.py by-prd`.

## Without bb

Set `"launcher": "cli"` in the config: sessions are detached `claude -p` processes, and the
schedule falls to launchd (macOS) or cron.

- Type `/wave start` in a Claude Code session in the repository; there is no control thread.
- Reports: `/wave`. Each session's result and errors: `.git/pa-waves/cli/<session>.json`, `.err`.
- `permission_mode` must let a headless session work: nobody can answer a prompt.
- `budget.per_prd_usd` is passed as `--max-budget-usd`, per `claude -p` run.
- Nothing retries a limit by itself; the controller resumes the session after the reset.
