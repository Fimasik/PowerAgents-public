---
description: "PRD queue control: one screen of state; start or stop the scheduled controller; hold and release PRDs"
disable-model-invocation: true
allowed-tools: Bash, Read
argument-hint: "[start|stop|hold N|release N|promote …]"
---

# /wave — control of the PRD queue

`tools/pa/wave.py` does all the work and spends no tokens. Run what the arguments call for and
print the output **unchanged**. Add no analysis, summary or advice of your own.

Arguments: `$ARGUMENTS`

| Arguments | Run |
|-----------|-----|
| none | `python3 tools/pa/wave.py brief` |
| `start` | `python3 tools/pa/wave.py attach; python3 tools/pa/wave.py schedule install && python3 tools/pa/wave.py brief` |
| `stop` | `python3 tools/pa/wave.py schedule remove && python3 tools/pa/wave.py detach` |
| anything else | `python3 tools/pa/wave.py $ARGUMENTS` — the same-named script command |

- `start` outside `bb`: `attach` says `BB_THREAD_ID` is not set; the schedule is installed anyway.
- A command that fails: show its message as printed and stop.
- A question about one PRD is answered by reading that PRD's `## Closure` (in `product/prd/` or the
  configured `prd_dir`), never the executor session's transcript.
- How to work with waves: `docs/wave-runbook.md`.
