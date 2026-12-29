# PowerAgents: the step-by-step guide

Russian version: [GUIDE.ru.md](GUIDE.ru.md).

This guide takes you from nothing to a feature landed on your main branch. Each section says
what a thing is for and what to type, then links to the file that owns the details. When this
guide and a linked file disagree, the file is right.

Read sections 1 to 4 once to install. Keep section 8 (which command when) and section 14
(troubleshooting) at hand afterwards.

## 1. What PowerAgents is

PowerAgents is a library of prompts and small scripts for [Claude Code](https://claude.com/claude-code).
It gives you slash commands that take an idea to a written spec, build it in an isolated git
worktree, verify the result with evidence, and keep what you learned.

It is not an application, a service or an SDK. There is nothing to deploy and no server to run.
The prompts are markdown files, the scripts are plain Python, and git is how changes are managed.

It has four layers:

- **Commands** are what you type. They parse arguments, start the work and enforce approval gates.
- **Agents** are separate contexts, used only where isolation helps: noisy research, a verdict
  from fresh eyes, parallel work.
- **Skills** hold the knowledge: instructions, templates and reference files read on demand.
- **Scripts** do the repeatable work that needs no judgment: running checks, managing the queue,
  adding up costs.

One rule ties them together: every fact lives in exactly one file (single source of truth, SSOT).
A skill's scope is in its own description, a feature is described in its PRD (the spec file), a
hypothesis in its hypothesis file.

It fits two kinds of work:

- software delivery: spec, build, verify, merge, also several tasks in parallel;
- product work around it: research, segments, hypotheses, competitor watching, estimates,
  landing pages and ad campaigns.

The full architecture is in [`CLAUDE.md`](CLAUDE.md).

## 2. Prerequisites

| You need | Why |
|----------|-----|
| Claude Code | runs the commands, agents and skills |
| git | worktrees, branches, landing, and the place where run state is stored |
| Python 3.9 or newer | the scripts use the standard library only: nothing to `pip install` |

Optional:

- `bb`, a tool that runs coding agents as threads. It is the default launcher of parallel runs.
  Without it, set the launcher to `cli` (section 12).
- `gh`, the GitHub CLI. Needed only for the `pr` landing mode, which opens pull requests
  (`tools/pa/forge.py`).
- For `/md-to-pdf`: pandoc, XeLaTeX and the PT Sans and PT Mono fonts. The command is written
  for macOS; the notes for other systems are in `.claude/commands/md-to-pdf.md`.

Check what you have:

```bash
python3 --version
git --version
claude --version
```

## 3. Install

First get a copy of the repository:

```bash
git clone <public-repo-url> ~/PowerAgents
```

Then pick one of two routes.

| Route | Pick it when |
|-------|--------------|
| A. Plugin | you want to try it, or you do not want to add anything to your project's `.claude/` |
| B. Symlink | you want the commands available in a project every time, without a flag |

### Route A: plugin

The repository is a Claude Code plugin named `power-agents`; its manifest is
`.claude-plugin/plugin.json`. Start Claude Code in your project with the `--plugin-dir` flag:

```bash
cd ~/code/my-project
claude --plugin-dir ~/PowerAgents
```

The flag loads the plugin for that session only, so pass it each time. The repository ships no
marketplace file: publishing it to a plugin marketplace is a step its owner has not taken here.

### Route B: symlink

Make your project's `.claude` a symlink to the `.claude` folder of the clone:

```bash
cd ~/code/my-project
ln -s ~/PowerAgents/.claude .claude
claude
```

This works when the project has no `.claude` folder yet. If it has one, use route A, or link
the `commands`, `agents` and `skills` folders one by one.

### Tell /pa-init where the framework is

`/pa-init` (section 4) copies scripts from your clone, so it must know where the clone is. It
looks at the plugin root first, then at the file `~/.claude/.sources.json`. With route B, or if
it reports "no framework source", create that file with the absolute path of your clone:

```json
{"sources": [{"path": "~/PowerAgents", "enabled": true}]}
```

You can also pass the path directly to the script: `python3 ~/PowerAgents/tools/pa/init.py apply --source ~/PowerAgents`.

### Update and check

- Update, both routes: `git -C ~/PowerAgents pull`, then start a new session.
- Then, in each project that was set up with `/pa-init`: `/pa-init --refresh`.
- Check that it works: type `/` in a session. You should see `/create-prd`, `/ship`, `/wave` and
  the rest. A plugin command may be shown with the prefix `power-agents:`.

## 4. Set up a project

Do this once per project, inside a Claude Code session in its repository.

1. Run `/init`. This is the standard Claude Code command that writes `CLAUDE.md`.
2. Run `/pa-init`.

`/pa-init` looks at the project and then asks everything in one message, each question with a
detected default, so you can answer "ok":

1. the commands that build, test and lint the project;
2. how finished work lands: `ff` (fast-forward into your default branch) or `pr` (pull request);
3. how often the controller ticks once you start a pool (nothing is scheduled before that);
4. the launcher: `bb` or `cli`;
5. the trace mode: `local` or `visible`, and whether the project is `public` (section 9).

It then writes into your project:

- `.poweragents/` with the config and an inventory of your project's own skills;
- a copy of the framework scripts in `tools/pa/`, stamped with their version;
- the PRD folder, if you had none;
- ignore rules, and a short PowerAgents section in your project's instructions file.

It never overwrites a config key you already set. The exact list of files, per trace mode, is in
`.claude/skills/wave-orchestration/references/project-setup.md`.

Later:

- `/pa-init --check` reports drift: outdated scripts, missing config keys, new skills.
- `/pa-init --refresh` copies the current scripts again and rewrites the skill inventory.

In `visible` mode, commit the new files. In `local` mode there is nothing to commit.

## 5. What every folder and file is

### The framework repository

| Item | What it is |
|------|------------|
| `.claude/commands` | slash commands, one markdown file each (section 8) |
| `.claude/agents` | agents, listed below |
| `.claude/skills` | skills: a short `SKILL.md` per folder, plus `references/` read on demand |
| `.claude/hooks/` | session start and end hooks, protection of `.claude/`, lessons index update |
| `.claude-plugin` | the plugin manifest |
| `.github/prompts/` | pointers to the prompts for clients other than Claude Code |
| `tools/pa` | scripts that your projects also get |
| `scripts` | tooling for this repository only |
| `docs` | [quick start](docs/QUICK-START.md), [wave runbook](docs/wave-runbook.md), harness assumptions, changelog, guides |
| `evals/` | tests of skill behaviour, run with `claude plugin eval` |
| `.poweragents` | this repository's own config for running its PRD queue |
| `CLAUDE.md` | architecture and working rules |
| `README.md` | short overview |
| `GUIDE.md`, `GUIDE.ru.md` | this guide in English and Russian |

### Agents

| Agent | What it does |
|-------|--------------|
| `researcher` | market, technology and user research; returns findings |
| `competitor-watcher` | studies one competitor from public sources |
| `evaluator` | checks a "done" claim with fresh context and gives a verdict |
| `prd-validator` | checks a PRD against the real code before it is queued |

### tools/pa

| Item | What it does |
|------|--------------|
| `prd.py` | lists, numbers, lints and verifies PRDs; runs their checks behind the safety gate |
| `wave.py` | the controller of parallel runs; uses no model |
| `init.py` | the scripted half of `/pa-init` |
| `evidence.py` | builds the evidence pack a reviewer reads |
| `usage.py` | spend per time window, session, PRD and command |
| `trace.py` | trace modes and the journal that links PRDs to commits |
| `forge.py` | opens, checks and merges pull requests for the `pr` mode |
| `cleanup.py` | removes a worktree's build output, saves its kept artifacts and removes orphaned Xcode DerivedData; the push hook asks it before it takes a PRD branch |
| `replay.py` | runs a shipped PRD again to compare models; a framework benchmark |
| `profiles/` | permission profiles for executor and reviewer sessions (section 11) |
| `templates/` | the first prompt of an executor session and of a reviewer session |
| `routing.json` | which model, effort, profile and verification a PRD gets |
| `prices.json` | dated model prices used to compute spend |
| `config.example.json` | every config key, with comments |
| `tests/` | unit tests |

### scripts

| Item | What it does |
|------|--------------|
| `validate_dependencies.py` | finds broken references between commands, agents and skills |
| `pre-commit-validate-dependencies.sh` | the git pre-commit hook that runs the validator |
| `run_tests.sh` | runs all unit tests and the skill budget check |
| `skill_budget.py` | checks that skill descriptions stay short and say when to load |
| `blast_radius.py` | shows which artifacts a change affects |
| `generate_dependency_diagram.py` | draws the dependency graph as a Mermaid diagram |
| `analyze_claude_usage.py` | statistics over your Claude Code sessions (helpers in `claude_stats/`) |
| `publish.py` | exports the public copy (section 15) |
| `public-manifest.json` | the list of what the public copy contains |
| `move_private.py` | one-time move of private material; not part of the public copy |
| `hooks/` | optional hook that cleans up worktrees on `git push` |
| `replay-fixtures/` | inputs for `replay.py` |
| `tests/` | unit tests |

### What commands write: the product/ folder

Commands save their results under `product/` in the project where you run them.

| Folder | What lands there |
|--------|------------------|
| `product/prd` | PRDs, one numbered file per unit of work |
| `product/review` | verification and review reports |
| `product/plans` | plans |
| `product/think` | refined specs from `/think` |
| `product/sessions` | session notes |
| `product/runbooks` | step-by-step operating notes |
| `product/UAT` | user acceptance testing notes |
| `product/lessons` | lessons from `/learn`, written for people |

Research, hypotheses, competitor files and marketing material get their own subfolders there too.

### What lands in a target project

| Item | What it is |
|------|------------|
| `.poweragents/config.json` | the project's settings |
| `.poweragents/config.local.json` | personal settings of this machine, never committed |
| `.poweragents/skills.json` | inventory of the project's skills |
| `tools/pa/` | the copied scripts, with a VERSION file |
| `tools/pa-project/` | your own check wrapper, only if a check needs one |
| `product/prd/` | your PRDs |
| a PowerAgents section | a few lines in `CLAUDE.md`, or in `CLAUDE.local.md` in `local` mode |
| `.claude/worktrees/` | the worktrees that sessions work in |

### State inside the git directory

Run state lives in the repository's git directory (usually `.git/`), outside the work tree. It is
never committed and is shared by all worktrees.

| Item | What it holds |
|------|---------------|
| `pa-waves/` | event journal, lock, inbox, prompts and reviews of parallel runs |
| `pa-evidence/` | evidence packs |
| `pa-trace/` | the journal that links PRDs to commits |
| `pa-approved-checks.json` | check commands the owner approved (section 10) |
| `pa-migrate-backup/` | backup made when a project is moved to `local` mode |

## 6. The lifecycle

The path from an idea to a lesson:

1. **Think it through.** `/think` refines a vague task: it looks up what it can, asks only the
   questions that change what gets built, and saves a spec. If the real unknown is whether anyone
   wants it, use `/hypothesis` instead and state how you would prove yourself wrong.
2. **Write the PRD.** `/create-prd` turns the spec or your description into a PRD: one file, one
   outcome, with checks a script can run.
3. **Build it.** `/ship` builds one PRD in your session and asks for approval. `/wave` builds many
   PRDs in parallel sessions without asking between them. Both follow the same execution rules in
   [`prd-execution`](.claude/skills/prd-execution/SKILL.md).
4. **Verify it.** `/pizdej` is the independent "is it really done?" check. It ends in PROCEED, FIX
   or BLOCKED, and the rules are in [`verification`](.claude/skills/verification/SKILL.md).
5. **Merge it.** `/merge` rebases your worktree branch and fast-forwards the target branch.
6. **Keep the lesson.** `/learn` records what worked or what went wrong. Changes to the
   methodology are proposed as a diff for you to approve, never applied on their own.

The gates, one sentence each:

- **PRD validation**: a PRD becomes `ready` only after it has been checked against the code and
  its blocking questions are settled.
- **Red checks**: before any code is written, the new checks must fail, so that passing means
  something.
- **GATE 1** in `/ship`: no code is written until you approve the plan.
- **Mechanical loop**: the checks, build, tests and lint must be green, within a limited number
  of fix rounds.
- **GATE 2** in `/ship`: you see the check, review and evaluator results before the commit.
- **Review gate** in `/wave`: medium and high risk work is landed only after mechanical checks
  and an evaluator session pass it.

## 7. The PRD format

A PRD is the single source of truth for one shippable piece of work. An agent should be able to
finish it in one run, and a person should be able to take over from it. The reasons *whether* to
build it belong earlier, in the `/think` spec or the hypothesis.

What you should know to read one:

- **Status** shows where it is: a draft is written, then it is ready, building, in review (for
  work that needs one) and shipped. A shipped PRD is frozen; a fix is a new PRD that names it.
- **Class** is the size and difficulty, `S`, `M`, `L` or `X`. It decides which model builds it.
- **Risk** is `low`, `medium` or `high`. It decides how the result is verified and who lands it.
- **Checks** are commands. Each acceptance criterion has one, and a script runs them, so "done"
  does not depend on what the agent says about itself.
- **Ask or assume**: only ambiguities with no safe default are listed as questions, a handful at
  most, each with what happens if nobody answers. Everything else is written down as an
  assumption.
- **One PRD, one run**: work too large for a single run is split into several PRDs linked by
  their dependencies.

PRDs are numbered in order. To see the next free number, or all PRDs:

```bash
python3 tools/pa/prd.py next-id
python3 tools/pa/prd.py list
```

The full format is in the [`prd-template`](.claude/skills/prd-template/SKILL.md) skill. You do
not need to write it by hand: `/create-prd` does.

## 8. Which command when

| Your situation | Command | What it produces | Details |
|----------------|---------|------------------|---------|
| I just installed it in a project | `/pa-init` | config, scripts, ignore rules | [file](.claude/commands/pa-init.md) |
| The task is still vague | `/think` | a refined spec in `product/think/` | [file](.claude/commands/think.md) |
| I know what to build | `/create-prd` | a PRD in `product/prd/` | [file](.claude/commands/create-prd.md) |
| Build one PRD or fix one bug, with approval | `/ship` | tested, reviewed commits | [file](.claude/commands/ship.md) |
| Build many PRDs in parallel | `/wave` | a queue that launches and lands sessions | [file](.claude/commands/wave.md) |
| Is it really done? | `/pizdej` | a verdict and, if needed, a report in `product/review/` | [file](.claude/commands/pizdej.md) |
| Bring a worktree branch back | `/merge` | a fast-forward of the target branch | [file](.claude/commands/merge.md) |
| Keep a lesson from this work | `/learn` | a lesson in `product/lessons/` | [file](.claude/commands/learn.md) |
| I have a business idea to test | `/hypothesis` | a hypothesis file and later a verdict on it | [file](.claude/commands/hypothesis.md) |
| Research a market, technology or product question | `/research` | a report in `product/research/` | [file](.claude/commands/research.md) |
| Which customers should we go after? | `/segment` | five ranked segments | [file](.claude/commands/segment.md) |
| What might this segment need? | `/research-segment` | hypotheses from web research and AI personas | [file](.claude/commands/research-segment.md) |
| What are competitors doing? | `/watch` | competitor snapshots and what changed since last time | [file](.claude/commands/watch.md) |
| Price a project from a brief or RFP | `/estimate` | an effort estimate and a client proposal | [file](.claude/commands/estimate.md) |
| I need a landing page | `/landing-page` | page design and copy | [file](.claude/commands/landing-page.md) |
| I need ads | `/generate-ads` | Meta and Google campaign specs | [file](.claude/commands/generate-ads.md) |
| Send a markdown document as PDF | `/md-to-pdf` | a PDF file | [file](.claude/commands/md-to-pdf.md) |

You do not have to name skills: they load by themselves when your request matches their
description.

## 9. Trace modes and public projects

"Traces" are the files and commit labels the framework leaves in your project. Two settings in
`.poweragents/config.json` control them: `trace` and `public`. The code that applies them is
`tools/pa/trace.py`.

### visible

The framework files and your PRDs are tracked by git, like any other file. Local files are added
to `.gitignore`. Commit subjects end with a label such as `(PRD-7)`. Choose it for your own
projects, and for teams: everyone sees the same queue.

A config without the `trace` key means `visible`.

### local

Nothing of the framework reaches git. The default for a newly set up project.

- Framework paths are listed in a marked block in `.git/info/exclude`, git's private ignore
  file. `.gitignore` is not touched.
- PRDs exist only in your main checkout; worktrees get copies of the framework files.
- No "shipped" or "claim" commits are made, so it suits a single owner, not a team.
- A file that was already tracked stays tracked: an ignore rule cannot hide it.

### public

`public` is a separate switch that works with either mode. When it is `true`, no commit subject,
branch name or pull request text names a PRD: no `(PRD-N)` labels, and pull requests have an
empty body. The link between PRDs and commits is then kept only in the local journal under the
git directory, which is never committed.

### Switch modes

For an existing project:

```bash
python3 tools/pa/init.py trace --mode local
python3 tools/pa/init.py trace --public true
python3 tools/pa/init.py trace --mode visible
```

Switching to `local` prints the `git rm --cached` commands for tracked framework files and does
not run them.

### Remove the traces

To take an existing `visible` project to `local`, commit everything, then:

```bash
python3 tools/pa/init.py migrate-local
```

It backs up the tracked framework files, changes the config, writes the exclude block and prints
the commands that stop tracking them. Git history still holds the old versions. Read the
migration section of `.claude/skills/wave-orchestration/references/project-setup.md` first: it
explains what checking out an old commit does to your local files.

`python3 tools/pa/init.py check` reports anything still tracked.

## 10. Check safety and approvals

A PRD's checks are shell commands, written by a model or by someone else. So before
`prd.py verify` runs any of them, it reads **all** of them and passes each through a safety gate.

### What is refused

In short, commands that could do damage outside the task:

- `sudo`, and deleting or writing outside the repository and temporary folders;
- writing into `.git/`;
- destructive git, such as `push`, `reset --hard` or `clean -f`;
- network access: `curl`, `ssh`, cloning from a remote, installing packages;
- stopping processes or changing scheduled jobs;
- running a script that git does not track, and shell text the gate cannot read reliably.

The full list is in the "Safety gate" paragraph of the
[`prd-template`](.claude/skills/prd-template/SKILL.md) skill.

The gate is frozen: it catches mistakes, not a determined attacker, and its known bypasses
are listed in [`docs/check-gate-known-limits.md`](docs/check-gate-known-limits.md).

### How to read a refusal

A refused check is not run. It is reported as `BLOCKED` with the reason, and the exit code is 3:

```text
BLOCKED by the check safety gate, not run: AC1; the owner reviews and approves them in a terminal: prd.py approve-check blocked.md
AC1=BLOCKED
    curl: network access
G1=PASS
```

`BLOCKED` is not the same as failing. The controller of parallel runs does not try to "fix" it:
the PRD is marked `NEEDS HUMAN`.

### Approve a command

Only the owner approves, by hand, in a real terminal:

```bash
python3 tools/pa/prd.py approve-check product/prd/007_my-feature.md
```

It shows each blocked command with the reason and asks `approve? [y/N]`. The approval covers that
exact text: edit the command and it must be approved again. In a parallel run, follow with
`/wave relaunch 7`.

Often the better fix is to rewrite the check so that it needs no approval, for example to work in
a temporary directory instead of using the network.

### What it does not protect from

This is a list of forbidden things that catches accidents. It is not a sandbox, and it does not
inspect everything: code passed to an interpreter such as `python3 -c`, `make` targets and the
contents of tracked scripts are examples it lets through. Read the checks of a PRD you did not
write before you run it.

## 11. Budget and limits

Parallel sessions spend money quickly, so the controller has brakes. They live in
`.poweragents/config.json`; the example with all keys and values is
`tools/pa/config.example.json`.

### budget

| Key | What it limits |
|-----|----------------|
| `window_usd` | spend in a 5-hour window |
| `weekly_usd` | spend over 7 days |
| `reserve_pct` | the share of each budget kept back: launching stops when the rest is used |
| `per_prd_usd` | spend per PRD: reported, and passed to each `claude -p` run with the `cli` launcher |

Without a `budget` key there is no spend gate. The gate only stops new launches; sessions already
running continue.

### recovery

What happens after a usage limit stops a session:

| Key | What it decides |
|-----|-----------------|
| `resume_max_context` | up to this context size the same session continues; above it a fresh one starts |
| `cache_ttl_s` | how long a session may sit idle before the same rule applies to a relaunch |

### Capacity

- `max_running`: how many sessions may run at once.
- `min_free_gb`: no launch when free disk space is below this.

### Profiles and models

Each session gets a permission profile from `tools/pa/profiles/`, which turns off tools it does
not need and so makes every request cheaper:

| Profile | Used for | What differs |
|---------|----------|--------------|
| `full` | class X | almost every tool |
| `lean` | classes M and L | no subagents, no advisor, no questions to the user |
| `minimal` | class S | like `lean`, and no skill tool |
| `review` | reviewer sessions | cannot edit or commit |

`lean` and `minimal` keep your claude.ai connectors on; `review` turns them off.

Model tiers in one sentence: the PRD's class picks the model and effort through
`tools/pa/routing.json`, with Sonnet as the lowest tier.

### Where you see spend

- `/wave` shows a spend line.
- `python3 tools/pa/usage.py window`: the 5-hour window and the last 7 days.
- `python3 tools/pa/usage.py by-prd`: cost per PRD.

Prices come from `tools/pa/prices.json`, which is dated: treat the sums as estimates. More in the
[`wave-orchestration`](.claude/skills/wave-orchestration/SKILL.md) skill.

## 12. Parallel runs with /wave

`/wave` runs your PRD queue: it starts a session in its own worktree for each PRD of a pool you
started, notices when one has landed, cleans up after it and collects its summary. The controller
is a script, so watching the queue costs no tokens.

Nothing starts by itself. `/wave start` takes the PRDs that are `ready` at that moment: that set is
the **pool**. A member starts when the PRDs it `needs` are shipped, no running PRD touches the same
files, and fewer than `max_running` sessions are running. A PRD made ready later waits for your
next `/wave start`. When nothing of the pool is left to do, the controller sends one "pool done"
message naming each PRD and why, removes the schedule and waits.

### Everyday commands

1. See what would start, without starting anything: `python3 tools/pa/wave.py tick --dry-run`.
2. Start: `/wave start`.
3. Status on one screen: `/wave`.
4. Read what finished: `python3 tools/pa/wave.py inbox --new`.
5. Keep a PRD from starting: `/wave hold 7`. Allow it again: `/wave release 7`.
6. Retry a stopped one: `/wave relaunch 7`.
7. Stop: `/wave stop` (running work still lands), or `/wave stop --hard` (stops every session).

A hold does not stop a session that is already running. `/wave stop` launches nothing more and
lets the running sessions land; then the pool ends. `/wave stop --hard` stops every running
session, marks those PRDs NEEDS HUMAN, removes the schedule, and leaves worktrees and branches.
After a pool has ended, `/wave relaunch 7` from the control thread reopens a pool for PRD 7;
`/wave release 7` only allows it again, and it launches with your next `/wave start`.

If you are already building a PRD by hand, hold it before the first start.

### With bb (the default launcher)

With `"launcher": "bb"`, open a thread in the repository and type `/wave start`. That thread
becomes the **control thread**: each new session is its child thread and reports its final answer
there. Telling a session "you are the control thread" means the same as `/wave start`. Use it for
the queue only, because its context is re-read at every report; write PRDs and review code
elsewhere.

### Without bb

Set `"launcher": "cli"`. Sessions become detached `claude -p` processes.

- Type `/wave start --control NAME` in a Claude Code session in the repository. NAME stands for the
  control thread; "pool done" goes to `inbox/pool.md` in the run state.
- Results and errors of each session are in the `cli/` folder of the run state.
- Nobody can answer a permission prompt, so `permission_mode` must let a headless session work.

### The schedule

`/wave start` installs a periodic tick: a `bb` automation, else launchd (macOS), else cron. The
controller removes it when the pool is done.

```bash
python3 tools/pa/wave.py schedule status
python3 tools/pa/wave.py schedule install --every 300
```

### Landing modes

`landing.mode` in the config:

- `ff`: finished work is fast-forwarded into the target branch locally. Low risk lands itself;
  medium and high risk wait for the review gate. Nothing is pushed.
- `pr`: the session pushes its branch and opens a pull request (needs `gh`); the controller
  merges it after CI, and after the reviewer for medium and high risk.

The owner's page, including what each state on the screen means, is the
[wave runbook](docs/wave-runbook.md). The command itself: `.claude/commands/wave.md`.

## 13. An end-to-end example

A small invented feature: a script `notes.py` should print the number of notes when run with
`--count`. The output of the scripts is real and trimmed; what the model says will differ in
wording.

### Refine the idea

```text
> /think add a way to see how many notes there are

Goal: print the note count from the command line.
Decisions: 1 (a --count flag, not a new script).
Spec: product/think/2026-01-15_note-count.md
Next: /create-prd product/think/2026-01-15_note-count.md
```

### Write the PRD

```text
> /create-prd product/think/2026-01-15_note-count.md

Created product/prd/001_count-flag.md (class S, risk low)
```

The PRD holds two checks: the new behaviour, and a guard that the script still runs. Before any
code exists, the first must fail and the second pass:

```bash
python3 tools/pa/prd.py verify product/prd/001_count-flag.md --red
```

```text
AC1=FAIL
G1=PASS
```

### Build it

Work in a worktree, so your main checkout stays free. A new worktree holds only committed files,
so commit the PRD first (this example uses `visible` mode; in `local` mode the PRD is not
committed, and you give `/ship` its full path in the main checkout):

```bash
git add product/prd/001_count-flag.md
git commit -m "docs(prd): count flag"
git worktree add ../my-project-count-flag -b count-flag
cd ../my-project-count-flag
claude
```

Start `claude` there the same way as in section 3: with `--plugin-dir`, or after making the same
symlink in the new folder.

```text
> /ship product/prd/001_count-flag.md

GATE 1: touch notes.py; 2 checks, 1 red now; class S, risk low. Approve?
> yes
...
GATE 2: checks PASS, code review 0 findings, evaluator PROCEED. Commit?
> (Enter)
```

The checks are now green:

```text
AC1=PASS
G1=PASS
```

To build it unattended instead, make sure the committed PRD has status `ready` and use `/wave start`. A dry run
shows what the controller would do:

```text
would launch 001 count-flag (sonnet, low)
```

### Get a second opinion

```text
> /pizdej this

PROCEED (mechanical): risk low, evidence pack green, small diff.
```

For riskier or larger work, an evaluator agent reads the evidence pack and writes a report.

### Merge

Still in the worktree session:

```text
> /merge

Merged: count-flag -> main, 3 commits, no conflicts.
Worktree: not cleaned up (you are still in it).
```

### Keep the lesson

```text
> /learn success

Saved a success pattern to product/lessons/patterns/ and updated the lessons index.
```

Later, from the main checkout, remove the worktree with the "Safe Cleanup Procedure" of the
`using-git-worktrees` skill, then push.

## 14. Troubleshooting

### No / commands after install

- **Symptom**: typing `/` shows none of the PowerAgents commands.
- **Cause**: the session was started without `--plugin-dir`, the symlink points nowhere, or the
  session was already open when you installed.
- **Fix**: route A, start with `claude --plugin-dir ~/PowerAgents`. Route B, check that
  `ls .claude/commands` lists files. Then start a new session.

### /pa-init stops

- **Symptom**: it stops with "run `/init` first", "no framework source", or a message that the
  execution rules resolve nowhere.
- **Cause**: the project has no `CLAUDE.md` or `AGENTS.md`; the framework location is unknown; or
  the framework skills are not visible from the project.
- **Fix**: run `/init`; create `~/.claude/.sources.json` (section 3); or install the skills by
  one of the two routes.

### prd.py cannot find PRDs

- **Symptom**: `list` is empty, or the queue ignores a PRD you wrote.
- **Cause**: the files are not in the folder named by `prd_dir`; the name does not look like
  `007_my-feature.md`; in `local` mode they are only in the main checkout; or, in `visible` mode,
  the PRD is not committed on the target branch.
- **Fix**: check `prd_dir` in `.poweragents/config.json`, the file name, and the PRD's status.
  `python3 tools/pa/prd.py lint <file>` tells you what is wrong with one file. If `wave.py` exits
  with code 2, the repository has no config: run `/pa-init`.

### A session is stalled or blocked

- **Symptom**: `/wave` shows `STALLED`, `BLOCKED` or `NEEDS HUMAN`.
- **Cause**: `BLOCKED` means it waits for another PRD or shares files with a running one.
  `STALLED` means the session stopped without landing. `NEEDS HUMAN` means a retry will not help.
- **Fix**: `BLOCKED` needs nothing. For `STALLED`, read the session's last answer, then
  `/wave relaunch N`. For the others, follow the table in the
  [wave runbook](docs/wave-runbook.md).

### A check is refused by the safety gate

- **Symptom**: `BLOCKED by the check safety gate`, exit code 3.
- **Cause**: the check command matches something the gate refuses.
- **Fix**: read the reason, then rewrite the check, or approve it in a terminal with
  `python3 tools/pa/prd.py approve-check <file>` (section 10).

### The budget reserve is reached

- **Symptom**: `/wave` shows `BUDGET` or `LIMIT`, and nothing new starts.
- **Cause**: spend reached the budget minus its reserve, or Claude's usage limit was hit.
- **Fix**: wait for the window to reset, or raise `window_usd` in the config. After a weekly
  limit, `/wave release --all` once it is over.

### A worktree is left behind

- **Symptom**: `git worktree list` shows worktrees of work that is already merged.
- **Cause**: `/ship` and `/merge` never remove the worktree they ran in. Only the wave controller
  cleans up its own.
- **Fix**: from the main checkout, copy any untracked reports you want to keep, then
  `git worktree remove <path>`. Never delete the folder with `rm -rf`: ignored files are lost
  without a warning. The full steps are the "Safe Cleanup Procedure" of the
  `using-git-worktrees` skill.

### A trace file appears in git status

- **Symptom**: in `local` mode, `git status` lists framework files.
- **Cause**: the exclude block is missing or incomplete, or the file was tracked before.
- **Fix**: `python3 tools/pa/init.py check` names the problem;
  `python3 tools/pa/init.py trace --mode local` rewrites the exclude block and prints the
  commands that untrack files.

## 15. Publishing and updating the public copy

This section is for the owner of the framework. The working repository is private; the public one
is a separate git repository with no shared history, built from committed work only.

### What goes in

The script `scripts/publish.py` reads the manifest, `scripts/public-manifest.json`:

- only the paths in its `include` list are exported, minus those in `exclude`;
- `product/` arrives as empty folders, without any of your PRDs or reports;
- `private/` is never exported;
- reference implementations in `docs/` and the one-time private-move script are excluded.

Every exported file is scanned for leaks, such as home folder paths and email addresses. A hit
stops the export before anything is written.

### Publish

1. Commit your work.
2. Do a dry run, which builds and scans but writes nothing:

```bash
python3 scripts/publish.py --target ../PowerAgents-public --dry-run
```

3. Export:

```bash
python3 scripts/publish.py --target ../PowerAgents-public
```

Before the first export, decide which name and email the public commits should carry: a new
target uses your global git identity.

### What you do by hand

The script never pushes and adds no remote. Once:

1. create an empty repository on GitHub;
2. add it as a remote of the public copy.

Each time: review the new commit in the public copy and push it.

### Update

Run the same export command after new commits. Files deleted here are deleted there, and an
unchanged source makes no commit. Recovery after an interrupted run is described in
[`README.md`](README.md), section "Publishing the public copy".

## 16. Where to go next

- [README.md](README.md): the short overview.
- [CLAUDE.md](CLAUDE.md): architecture and working rules.
- [Quick start](docs/QUICK-START.md): which command for which situation.
- [Wave runbook](docs/wave-runbook.md): operating parallel runs.
- [prd-template](.claude/skills/prd-template/SKILL.md): the PRD format.
- [prd-execution](.claude/skills/prd-execution/SKILL.md): how a PRD is built.
- [verification](.claude/skills/verification/SKILL.md): how "done" is proven.
- [wave-orchestration](.claude/skills/wave-orchestration/SKILL.md): the controller in detail.
- [This guide in Russian](GUIDE.ru.md).
