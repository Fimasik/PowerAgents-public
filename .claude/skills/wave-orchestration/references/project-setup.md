# Project setup: what `/pa-init` writes and why

The framework knows no project. Everything project-specific is generated into the project by
`/pa-init` (launcher) and `tools/pa/init.py` (every deterministic step). Path for a new or an
existing repository: `/init` → `/pa-init` → `/create-prd` → `/wave start`.

## What init writes

| File | Tracked (`visible`) | Tracked (`local`) | Why |
|------|---------|---------|-----|
| `.poweragents/config.json` | yes | no | the queue's config; detected checks, landing, launcher, `trace`, `public` |
| `.poweragents/config.local.json` | no | no | `skill_roots` of this machine: where the framework skills live |
| `.poweragents/skills.json` | yes | no | inventory of the project's skills; `/create-prd` fills a PRD's `skills:` from it |
| `tools/pa/` + `tools/pa/VERSION` | yes | no | a copy of the framework scripts (framework commit and date): the project runs on CI and on machines without the framework |
| `.gitignore` | yes | not touched | `visible`: gains `.poweragents/config.local.json`, `.claude/settings.local.json` and the worktree dir once |
| `<git common dir>/info/exclude` | — | — | `local`: the block between `# PowerAgents trace=local begin` and `… end` lists every framework path |
| `product/prd/` | yes | no | created only when the project has no PRD directory |
| `CLAUDE.md` section | yes | — | ≤ 12 lines appended by the model; the owner's text is never rewritten |
| `CLAUDE.local.md` section | — | no | the same section in `local` (`detect.claude_section_file`); Claude Code loads it next to `CLAUDE.md` |
| `tools/pa-project/` | yes | no | only when a check needs a wrapper (environment, arguments, an Xcode scheme) |

`trace: local` (the default of a new project) excludes `.poweragents/`, `tools/pa/`,
`tools/pa-project/`, the PRD dir, `product/`, `CLAUDE.local.md`, `.claude/settings.local.json`
and the worktree dir. A path that already holds a tracked file is not excluded (an exclude rule
cannot hide it); apply lists it as "kept tracked". An existing config without `trace` gets
`visible`: init never moves a project to `local` by itself. `public: true` (independent of
`trace`) drops the `(PRD-N)` tag from commit subjects and pull-request titles and sends a pull
request with an empty body. Both modes keep the local journal `<git common dir>/pa-trace/`
(`tools/pa/trace.py`), which links PRDs to commits for wave, promote and replay.

Rules: an existing config key is never overwritten (`_generated` names the keys init wrote);
a second run changes no file; nothing is deleted or renamed; nothing is installed outside the
repository. Framework source, in order: `--source PATH`, `$CLAUDE_PLUGIN_ROOT`, the enabled
entries of `~/.claude/.sources.json`. No source → exit 2, nothing written. The skill named by
`executor_rules` resolves nowhere → exit 3: the project is not ready.

## Config keys init writes

| Key | Default | Meaning |
|-----|---------|---------|
| `prd_dir` | detected, else `product/prd` | where PRDs live; numbering continues after the highest id |
| `checks` | detected `build`, `test`, `lint` | commands the evidence pack and executors run |
| `landing` | `{"mode": "ff", "target": <default branch>}` | `ff` local fast-forward or `pr` |
| `launcher` | `bb` | `bb` threads or `cli` (detached `claude -p`) |
| `executor_rules` | `prd-execution` | the rules every session reads first (skill name or path) |
| `profile_extra` | `{"deny": [], "env": {}}` | project additions to the executor profiles |
| `schedule` | only when answered | period of the scheduled controller |
| `trace` | `local` for a new project, `visible` for an existing config | whether framework files and PRDs are tracked |
| `public` | `false` | `true`: no `(PRD-N)` in commit subjects and pull-request titles |

Every other key keeps the default of `tools/pa/wave.py` (see `tools/pa/config.example.json`).

## Commands

- `init.py detect` — JSON: stack, proposed checks with their source file, default branch,
  remotes, PRD directory, highest id, old-format PRDs, a home-made wave tool, CI, `CLAUDE.md`
  size, project skills, `migration` steps.
- `init.py apply [--answers FILE]` — writes the files above.
- `init.py skills` — re-writes `.poweragents/skills.json`.
- `init.py check` (`/pa-init --check`) — exit 1 with the drift: tools differ from the source,
  config keys missing, skills not in the inventory, descriptions not trigger-first,
  `CLAUDE.md` over 200 lines, a tracked `.claude/settings.local.json`, rules that do not resolve.
- `init.py refresh` (`/pa-init --refresh`) — re-copies the tools, re-writes the inventory, checks.
- `init.py trace [--mode local|visible] [--public true|false]` — switches an existing project:
  rewrites the two keys and the exclude block; prints (never runs) the untrack commands.
  `check` in `local` also reports tracked framework paths and missing exclude entries.

## A project adds its own skill

1. `.claude/skills/<name>/SKILL.md` with a trigger-first description ("Use when …") — executors
   and `/create-prd` match on it.
2. `/pa-init --refresh` — the skill enters `.poweragents/skills.json`.
3. `/create-prd` now proposes it in a PRD's `skills:`; the `minimal` profile loads only those.

## Migrating a project that has its own queue

init reports and never touches: old-format PRDs (letter suffixes, no `## Checks` block) and a
home-made queue or wave tool. Steps for the owner:

1. Let the home-made tool finish what it runs; stop its schedule.
2. Write each open item as a new PRD (`/create-prd`); ids continue after the highest old id.
3. Old PRDs stay as they are; rewrite one only when it is executed again.
4. Retire the home-made tool in a commit of your own; then `/wave start`.

## Migration to trace local

For an existing `visible` project that should stop showing framework traces. Single owner only:
`claim.strategy git` falls back to `none`; a team stays `visible`.

1. Commit everything, then `python3 tools/pa/init.py migrate-local` (add `--public true` to drop
   the tags too). It writes `trace: local`, then copies the tracked framework files
   (`.poweragents/`, `tools/pa/`, `tools/pa-project/`, the PRD dir; never the rest of `product/`)
   to `<git common dir>/pa-migrate-backup/<stamp>/` (a one-time copy), removes the `.gitignore`
   block, moves the `## PowerAgents` section (that exact heading only) out of `CLAUDE.md` into
   `CLAUDE.local.md` (or `.claude/rules/poweragents.md` for an `AGENTS.md`-only project), writes
   the exclude block and prints the `git rm --cached` commands. `--apply` runs them too.
2. Untrack (unless `--apply` did), run `init.py trace --mode local` again to exclude those paths,
   and commit (`git add -u && git commit -m "chore: stop tracking local tooling"`).
   `init.py check` reports anything still tracked, the `.gitignore` block or the `CLAUDE.md`
   section as drift.
3. **The history keeps the files.** Checking out a commit from before the migration writes the
   tracked versions over your local PRDs and config, and switching back to a newer commit
   deletes them. Other worktrees and branches made before the migration still track them until
   they are rebased onto the migration commit — do not merge such a branch as is. Restore after
   an accident: `cp -R <git common dir>/pa-migrate-backup/<stamp>/. <main checkout>/` (the
   backup holds the config as migrated: trace and public stay). Rewriting
   the history is out of scope.
4. By hand instead: `init.py trace --mode local` writes the key and the exclude block and prints
   the untrack commands without running them (no backup).
5. Back: `init.py trace --mode visible` removes only the exclude block and writes the
   `.gitignore` block.

## Repairing the journal (public)

In `public` the journal is the only link between a PRD and its commits.
`python3 tools/pa/trace.py audit` lists PRDs whose rows no local branch reaches (a rebase or an
amend rewrote them) and no row of the same patch replaces; `promote` refuses such a PRD. Rows
journalled in flight and rewritten before the landing are marked superseded when the PRD lands
(`<git common dir>/pa-trace/superseded.jsonl`). `trace.py rejournal --range <to>..<day branch>`
re-links rewritten commits by their patch (an amend that changed the patch: by the lost row's
subject) and marks the rows they replace superseded; `trace.py record --prd N --range A..B
[--landed]` links commits by hand (`--landed` also marks the PRD's rows off the target
superseded); `trace.py which REV [--base B]` names the PRD of
a commit or range. Replay (`tools/pa/replay.py`, framework only) reads PRDs from git refs and
needs `visible`.
