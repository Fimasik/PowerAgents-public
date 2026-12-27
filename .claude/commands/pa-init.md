---
description: "Prepare this repository for PowerAgents after the standard /init: config with detected checks, tools/pa with a version stamp, ignore rules, skill inventory, CLAUDE.md audit"
disable-model-invocation: true
allowed-tools: Bash, Read, Edit, Write
argument-hint: "[--check | --refresh]"
---

# /pa-init — prepare a project for PowerAgents

`tools/pa/init.py` does every deterministic step; this command asks the owner once and does the
few things only a model can. The framework never learns about the project: everything
project-specific is written into the project. Reference: the `wave-orchestration` skill,
`references/project-setup.md`.

`PA` below is the project's `tools/pa` when it holds `init.py`, otherwise the framework's
(`$CLAUDE_PLUGIN_ROOT/tools/pa`, or `tools/pa` of the framework checkout named in
`~/.claude/.sources.json`).

## Arguments

- `--check` — run `python3 PA/init.py check`, print the output unchanged, stop.
- `--refresh` — run `python3 PA/init.py refresh` (re-copies the tools, re-writes the skill inventory,
  then runs `check`), print the output unchanged, stop.
- No argument — the full run below.

## 1. Detect

Run `python3 PA/init.py detect` and keep the JSON. If `claude_md` is `null` and `agents_md` is
false, say "run `/init` first" and stop.

## 2. One round of questions

Ask everything in **one message**, each question with the detected default, so the owner can
answer "ok" to all:

1. Check commands — `build`, `test`, `lint` from `checks` (the file each came from in brackets;
   empty when nothing was found).
2. Landing — `ff` into `default_branch` (default) or `pr`.
3. Schedule period — `schedule.every_s` (default 120 s). Nothing is scheduled now: the owner's
   first `/wave start` installs the schedule together with its pool.
4. Launcher — `bb` (default) or `cli`.
5. Trace mode — only when `config_exists` is false: `local` (default: no framework file or PRD
   reaches git; PRDs stay in the main checkout) or `visible` (PRDs and tools tracked; say so when
   detect shows a project that already tracks its PRDs) — and `public` (default no: yes drops the
   `(PRD-N)` tag from commit subjects and pull-request titles). An existing config keeps its mode
   (absent: `visible`); switching is `init.py trace --mode local`, see `project-setup.md`.

## 3. Apply

Write the answers to a JSON file in the scratchpad (`{"checks": {...}, "landing": {"mode": ...,
"target": ...}, "launcher": ..., "trace": ..., "public": ...}`; leave out what the owner accepted as detected), then run
`python3 PA/init.py apply --answers FILE` (it also writes the skills inventory).

- Exit 2: no framework source — print the line and stop.
- Exit 3: the execution rules resolve nowhere — print the line, say where the framework skills
  must be (plugin, `~/.claude/skills`, or the framework checkout) and stop. The project is not
  ready.

## 4. Model-only work (each item only when detect shows the need)

- **Check wrapper**: when a check is in `needs_wrapper` or the owner's command needs environment
  or arguments a one-liner cannot hold, write `tools/pa-project/check.sh <kind>` and point the
  config's check at it. Never edit `tools/pa/` — it is the framework's copy.
- **PowerAgents section** in the file `claude_section_file` of a second `detect` after apply
  (`CLAUDE.local.md` in `trace: local`, never committed; `.claude/rules/poweragents.md` when the
  project relies on `AGENTS.md` alone, so no CLAUDE file appears next to it; else `CLAUDE.md`).
  The wave controller copies that file into each worktree; a `/ship` or `claude --worktree`
  worktree does not get it by itself: `/ship` copies it in; a `claude --worktree` session reads
  only the main checkout's copy if you copy it. When it has none,
  append one, headed exactly `## PowerAgents` (what `migrate-local` moves), of at most 12 lines:
  PRDs live in `prd_dir` (next id from `python3 tools/pa/prd.py next-id`); they are executed by
  `/wave` sessions or `/ship`; the check commands; the three hard prohibitions (no edits
  outside the PRD's `touch` list, no `--no-verify` or `--force`, never edit a shipped PRD).
  Append only — never rewrite the owner's text.
- **`CLAUDE.md` audit**: list sections that belong in a skill or a reference file because they
  are read in every session (long how-tos, reference tables, history). Suggestions only; apply
  one only on the owner's yes.
- **Migration**: print `migration` from detect as is (old-format PRDs, a home-made queue or wave
  tool). Do not touch those files.

## 5. Finish

Never install a schedule here: a schedule without a pool launches nothing, and the first
`/wave start` installs one with its pool.

Final output, at most 6 lines: what was written (from apply's output), what the owner still
has to do (commit the new files — `visible` only: in `local` they are excluded, nothing to
commit — the migration steps, `/create-prd` for the first PRD, then
`/wave start`).
