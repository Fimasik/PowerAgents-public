# PowerAgents

A curated library of reusable AI agent prompts for Claude Code, organized by
business function. Not a software application — markdown templates invoked
across projects. Tests exist for the scripts only (`bash scripts/run_tests.sh`);
git is the change management.

### Four layers

```
Commands (thin launchers) → Agents (context boundaries) → Skills (knowledge, references/ on demand)
                                  Scripts (deterministic work)
```

- **Commands** parse args, dispatch, enforce gates — no methodology inline, they reference skills.
- **Agents** exist only where isolation pays (noisy research, fresh-eyes verdicts, parallelism); domain knowledge comes from `skills:` frontmatter, not the agent prompt.
- **Skills** are knowledge, instructions, templates — lean hub `SKILL.md` + `references/` files read on demand.
- **Scripts** do repeatable, checkable work: `tools/pa/` ships to projects (`/pa-init` copies it), `scripts/` is for this repo only.

Full architecture, SSOT rules, and the pre-commit dependency validator are documented in [`CLAUDE.md`](CLAUDE.md).

---

## Installation

1. **Clone or copy** this repository:
   ```bash
   git clone https://github.com/Fimasik/PowerAgents-public.git
   ```
2. **Symlink `.claude/`** into your project (recommended over copying, so updates propagate):
   ```bash
   ln -s /path/to/PowerAgents/.claude .claude
   ```
3. **Start Claude Code** in your project directory — commands and agents are available immediately.
4. **New or existing project**: `/init` (standard Claude Code) → `/pa-init` (config with the
   detected checks, `tools/pa/` with a version stamp, skill inventory) → `/create-prd` →
   `/wave start`. `/pa-init --check` reports drift; `/pa-init --refresh` updates the tools.
5. **Launcher**: `/wave` starts sessions through `bb` (the bb thread launcher) by default.
   `bb` is optional: `"launcher": "cli"` in the config runs them as detached `claude -p`
   processes instead. Details in [`docs/wave-runbook.md`](docs/wave-runbook.md), section "Without bb".

---

## Start Here

| I want to... | Read |
|---|---|
| Learn it step by step, from install to publishing | [`GUIDE.md`](GUIDE.md) (English), [`GUIDE.ru.md`](GUIDE.ru.md) (Russian) |
| Know which command to run for a given situation | [`docs/QUICK-START.md`](docs/QUICK-START.md) |
| Understand the architecture, SSOT rules, worktree workflow | [`CLAUDE.md`](CLAUDE.md) |
| See what a specific skill covers | Its frontmatter `description:` in `.claude/skills/*/SKILL.md` — the only source of truth for skill scope |

This README stays intentionally short: command/skill descriptions live in exactly one place (their own frontmatter) to avoid the drift a duplicated catalog invites.

---

## Commands

Names only; the purpose of each is in its frontmatter `description:` and in [`docs/QUICK-START.md`](docs/QUICK-START.md).

- **Build and ship**: `/create-prd`, `/ship`, `/merge`, `/wave`, `/pa-init`, `/think`
- **Verify and learn**: `/pizdej`, `/learn`
- **Research and product**: `/research`, `/watch`, `/research-segment`, `/segment`, `/hypothesis`, `/estimate`
- **Marketing**: `/landing-page`, `/generate-ads`
- **Utility**: `/md-to-pdf`

Agents live in `.claude/agents/`, skills in `.claude/skills/`; both are found by their frontmatter.

## Verification

Before claiming any work complete, run `/pizdej`. The protocol is
`.claude/skills/verification/SKILL.md`.

---

## Continuous Learning

```
Task → /pizdej → /learn → Artifact → Proposed Diff → User Approval → Methodology Update
```

`/learn` extracts success patterns, prevention rules, or post-mortems into
`product/lessons/{patterns,rules,post-mortems}/` and updates
`product/lessons/INDEX.md`. Methodology changes (edits to `.claude/`) are
always rendered as a proposed diff inside the lesson artifact — never
auto-applied. See `docs/harness-assumptions.md` for the registry of harness
assumptions and the prune ritual (component-disable + model-downgrade tests).

---

## AJTBD Research Workflow

```bash
# 1. Generate segment hypotheses (web research + AI personas)
/research-segment "gift app" "busy parents" --marketing

# 2. Track the top hypothesis through its lifecycle
/hypothesis new "gift app" "busy parents"
/hypothesis ship H-001 product/prd/007_gift-suggestions.md
/hypothesis ship H-001 --live          # after shipping, test window starts
/hypothesis validate H-001 results.md  # binary verdict: validated/invalidated/killed
```

Alternative — real interviews instead of AI personas (script: `ajtbd-methodology`
skill; `/interview` and `/job-graph` are [archived](archive/README.md)):
```bash
/create-prd "Help parents find age-appropriate gifts"
```

### JTBD statement format
```
When [situation]
I want to [action]
So that [outcome]
```

### Four Forces (adoption analysis)
**Push** (pain with current solution) · **Pull** (attraction to new solution) ·
**Anxiety** (fear of change) · **Habit** (comfort with status quo). Anxiety and
Habit are the invisible forces that kill adoption even when Push and Pull are
strong — always investigate them.

---

## Worktree Workflow

Parallel sessions, cleanup at push time and the never-`rm -rf` rule are described in
[`CLAUDE.md`](CLAUDE.md), section "Worktree Workflow".

---

## Project Structure

```
PowerAgents/
├── .claude-plugin/   # plugin manifest
├── .claude/
│   ├── agents/       # agents (research, quality)
│   ├── commands/     # slash commands (thin launchers)
│   ├── skills/       # skills (hubs with references/ for progressive disclosure)
│   └── hooks/        # session-start/end, protect-claude-dir, update-lessons-index
├── .github/prompts/  # prompt pointers for non-Claude-Code clients
├── tools/pa/         # scripts shared with projects (copied by /pa-init); with tests/
├── scripts/          # scripts for this repo only; with tests/
├── evals/            # skill and verification eval suite
├── archive/          # retired commands and agents, restore per archive/README.md
├── docs/             # QUICK-START.md, wave-runbook.md, harness-assumptions.md, guidelines-changelog.md, agent-guides/
├── product/          # prd/, research/, hypotheses/, review/, lessons/, sessions/, marketing/
├── README.md         # This file — short overview
└── CLAUDE.md         # Architecture, SSOT rules, working conventions
```

---

## Tech Stack (assumed by `typescript-patterns` / `design-system-knowledge` skills)

- **Frontend**: React, Next.js
- **Backend**: Node.js, Fastify
- **Language**: TypeScript (strict)
- **Styling**: Tailwind CSS
- **Testing**: Vitest, Playwright
- **Database**: PostgreSQL, Supabase

These are defaults the skills assume when writing code examples — not a
constraint on what PowerAgents itself can be used with.

---

## Improving the System

1. After a session, note recurring errors or successful patterns.
2. Run `/learn success` or `/learn failure` to formalize a lesson.
3. Methodology changes ship as a proposed diff — review and apply manually.
4. Track changes in `docs/guidelines-changelog.md`.

Quarterly (and after each major model release): run the harness-assumptions
prune ritual in `docs/harness-assumptions.md` — component-disable test and
model-downgrade test — to catch components or model-tier assignments that no
longer earn their cost.

---

## Publishing the public copy

The working repo is private; the public copy is a separate git repo with no shared
history, built from this repo's `HEAD` (committed work only, never uncommitted edits).

- `scripts/public-manifest.json` is the allowlist: the `include` paths are exported,
  `product/` arrives only as empty `.gitkeep` skeleton folders, and the public
  `.gitignore` is generated from its `public_gitignore` lines.
- Personal material lives in the git-ignored `private/` folder and is never exported:
  the script refuses a manifest that includes `private/` and a HEAD that tracks
  anything under it. The manifest's optional `exclude` list (path prefixes, a trailing
  `/` for a directory) drops paths that `include` would otherwise export.
- Check first: `python3 scripts/publish.py --target ../PowerAgents-public --dry-run`
  builds and scans the export and checks the target, and writes nothing.
- Publish: `python3 scripts/publish.py --target ../PowerAgents-public`. A new target
  becomes its own git repo; each run makes at most one commit,
  `Update public snapshot (source <sha>)`, with the target's git identity.
- Identity: a new target has no repo-local config, so its first commit carries your
  global `user.name` and `user.email`, which then become public. To publish under
  another identity, create the target first (`git init ../PowerAgents-public`, then
  `git -C ../PowerAgents-public config user.name ...` and `user.email ...`) and run
  the script on it. Git never guesses an identity here: with none configured the
  script refuses.
- Run it again after new commits here to update the copy: files deleted here are
  deleted there, and an unchanged source makes no commit.
- The leak scan reads every exported file as bytes. An absolute home-directory path,
  an email outside the manifest's allow lists, the private client folder's name, the
  private product name or the client-agreement abbreviation fails the export, naming the file, before the
  target is touched. So do a non-text file (unless listed in `scan.binary_allow`), and
  an exported path that this repo's own `.gitignore` ignores, i.e. private material
  that was force-added back (unless listed in `scan.ignored_allow`). Path names are
  scanned too. Fix the file here and commit; do not loosen the scan.
- It refuses a target with uncommitted changes, a target inside this repo or inside
  another repo, a target that contains this repo, and another checkout (worktree) of
  this repo.
- If a step fails after the target was written (a failing hook in the target, for
  example), the script resets the target's index and tracked files to its last commit
  and removes the files it added; ignored files are left alone. Should a run be
  interrupted before that, recover by hand with
  `git -C ../PowerAgents-public reset -q && git -C ../PowerAgents-public checkout HEAD -- .`
  and `git -C ../PowerAgents-public clean -n` to see the leftovers to delete.
- It never pushes and adds no remote: the owner reviews the commit and pushes the
  public repo by hand.
