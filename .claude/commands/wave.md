---
description: "PRD queue control: one screen of state; start a pool of the ready PRDs or stop it; hold and release PRDs"
disable-model-invocation: true
allowed-tools: Bash, Read
argument-hint: "[start [--control NAME]|stop [--hard]|hold N|release N|promote …]"
---

# /wave — control of the PRD queue

`tools/pa/wave.py` does all the work and spends no tokens. Run what the arguments call for and
print the output **unchanged**. Add no analysis, summary or advice of your own.

Arguments: `$ARGUMENTS`

| Arguments | Run |
|-----------|-----|
| none | `python3 tools/pa/wave.py brief` |
| `start [args]` | `python3 tools/pa/wave.py start [args]` |
| `stop [--hard]` | `python3 tools/pa/wave.py stop [--hard]` |
| anything else | `python3 tools/pa/wave.py $ARGUMENTS` — the same-named script command |

- `start` is the owner's command: a pool of the PRDs ready now. It records this thread as the
  control thread, installs the schedule (`schedule install`), runs one tick and prints the brief.
  When the pool is done the controller tells this thread, removes the schedule and waits for
  the next `start`. The owner saying "you are the control thread" means `start`.
- `start` outside `bb`: pass `--control NAME`; without it the script exits 2 and changes nothing.
- `stop` launches nothing more and lets running work land; `stop --hard` stops every session too.
- A command that fails: show its message as printed and stop.
- A question about one PRD is answered by reading that PRD's `## Closure` (in `product/prd/` or the
  configured `prd_dir`), never the executor session's transcript.
- How to work with waves: `docs/wave-runbook.md`.
