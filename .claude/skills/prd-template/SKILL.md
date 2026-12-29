---
name: prd-template
description: Use when writing a PRD or turning a feature or bug into a buildable spec ("оформи PRD", "напиши ТЗ", "spec this out"). Execution format for one-shot agent delivery - executable acceptance criteria, JSON checks, ask-vs-assume, decomposition gate.
---

# PRD Template (Execution Format)

A PRD is the single source of truth for **one shippable unit of work**. It is written to be:

1. **Executable by an AI agent in one run** — enough context to finish without a second pass;
2. **Readable by a human who takes over** if the agents fail — why, what to touch, what "done" means;
3. **Explicit about uncertainty** — when the implementer is unsure, it says *escalate*, not *guess*.

Product rationale — JTBD, Four Forces, RICE, "should we build this" — lives **upstream** in the
hypothesis (`H-NNN`) or `/think` spec, NOT here. A PRD assumes that decision is already made and
answers one question: **build exactly this, verifiably.**

Prose stays markdown; only the frontmatter and the checks block are machine-read — by
`tools/pa/prd.py` (`lint`, `verify`, `status`, `freeze-check`; the pre-commit hook runs `lint` and
`freeze-check` on every staged PRD).

## Format

````markdown
---
id: PRD-NNN
status: draft | ready | building | review | shipped
class: S | M | L | X
type: feature | fix | refactor | docs | tooling | research
risk: low | medium | high
needs: [N, ...]      # PRDs that must ship first (integers)
fixes: [N, ...]      # shipped PRDs whose behaviour this one changes (integers)
touch: [path, dir/, ...]
created: YYYY-MM-DD
# optional: model, effort, skills, owner
---

# [Title — the single outcome]

## Why  (≤5 lines — for the human who reads this cold)
- Trigger: [event/condition making this needed now]
- Problem: [the concrete gap]
- Done looks like: [observable end state]
<!-- Product rationale (JTBD / Four Forces / RICE) lives in the hypothesis or /think spec, not here. -->

## Context for Execution  (self-contained — no external hunting)
- **Touch**: `path/file.ext` — [current behavior → what changes]
- **Reuse**: `path:symbol` — [existing pattern to follow]  (verified to exist)
- **Assumptions about current state**: [each explicit + falsifiable]

## Tests first
[The tests or checks written and run red BEFORE implementation, and the commit that holds them.]

## Open Questions / Escalation
Blocking questions only (max 5). Anything with a reasonable default is NOT blocking —
record it as an Assumption above and proceed. Empty table = nothing blocks.

| # | [NEEDS CLARIFICATION] question | Ask | Default if unanswered |
|---|--------------------------------|-----|------------------------|
| Q1 | [material ambiguity, >1 reasonable reading] | operator \| orchestrator | [what happens if silent] |

## Checks
```json
{"checks": [
 {"id": "AC1", "ac": "GIVEN [state] WHEN [action] THEN [outcome]", "cmd": "<command, exit 0 = pass>"},
 {"id": "AC2", "ac": "GIVEN … WHEN … THEN …", "manual": "<exact step a human performs>"},
 {"id": "G1", "kind": "guard", "ac": "the test suite stays green", "cmd": "<test cmd>"}
]}
```

## Out of Scope
[Deliberate exclusions a reader might assume in-scope. NOT status quo. → Inclusion Rules below.]

## Decomposition  (one PRD = one run)
[files N / layers N. Atomic → "Single run." | Split → the consecutive PRDs, linked by `needs`.]

## Dependencies / References
- Needs PRD-N: [what it provides]
- Implements: [H-NNN / /think spec / design doc]

## Progress  (only while building — ≤5 lines)
- done: … / in work: … / next: …
````

## Checks block

Exactly one ```` ```json ```` block holding `{"checks": [...]}`. Each check:

| Key | Meaning |
|-----|---------|
| `id` | unique in the PRD: `AC1…` for criteria, `G1…` for guards |
| `ac` | one GIVEN / WHEN / THEN sentence |
| `cmd` | run with `bash -c` from the repo root; exit 0 = PASS |
| `kind` | `new` (default): fails before the work, passes after · `guard`: passes before and after |
| `manual` | instead of `cmd`: a step a human performs; reported as MANUAL, never run |
| `timeout_s` | optional, an integer 1–3600: seconds for this check; without it `verify.timeout_s` from `.poweragents/config.json` applies, else 300 |

`python3 tools/pa/prd.py verify <prd> --red` before work: every `new` check must fail and every
guard pass — a `new` check that already passes proves nothing. `verify <prd>` after work: all
non-manual checks pass. Each run prints `ID=PASS|FAIL|MANUAL`; only a real run flips a check.
Editing or deleting a check to force a pass is prohibited.

**Safety gate.** Before any `cmd` runs, `prd.py` gates every check of the PRD against a
denylist: `sudo`, `rm`/`unlink`/writers/redirects outside the repo and the temp dirs (and
into `.git/` or the allowlist), `rm -r` of the root or `/`, `cd` anywhere it cannot prove is
inside, a download or unreadable text fed to a shell, `find -delete/-exec`, `shred`,
destructive git (`push`, `reset --hard`, `clean -f`, `checkout` of paths, `restore`,
`branch -D`, `stash -u`, `config --global`, `-c alias.*`, a push or fetch to the repo itself
that moves refs), `chmod -R`, `dd`, `mkfs`, `rm` of a temp root itself (only entries below
`/tmp`, `$TMPDIR` or a `mktemp` dir), network (`curl`, `ssh`, `git clone|fetch|pull` from
anything but a local path inside the repo or a temp dir, package installs and runners such as
`npm ci`, `npx`, `pip install`, `brew install`), `kill`, `launchctl`, `crontab`, a shell under
`xargs`, shells it does not model (`fish`, `csh`, `pwsh`), `prd.py approve-check`, `let`,
`declare -i`, an assignment inside arithmetic (`$(( ))`, `$[ ]`, a `${s:offset}` or
`${a[sub]}`), arithmetic that reads a name not assigned once at the top to plain digits (so
`[[ $? -eq 0 ]]` and `[[ "$n" -ge 2 ]]` are refused: write `[ "$n" -ge 2 ]`), `${!name}`,
`bash -O NAME` (except `extglob`; each `O` of a cluster such as `-OO` names its own
option), a `(` glued to a word in `-O extglob` or zsh text (`@(`, `.@(git)`, `.g(i)t`; in zsh also
one that opens a word after the command, `rm (.git|x)`), a `$` right before a
backslash-newline, `exec -a`/`exec -l` before a shell (also a quoted `"exec"` or `\exec`), a
quoted `"[["` or `"]]"` and `;`, `&` or `|` inside `[[ ]]`, an `-i` or `-n` option of the
declare family made by a brace list (`{-i,}`), a subscript in a name operand of `read`,
`printf -v`, `mapfile`, `getopts` or the declare family, a `test -v`/`[ -v` operand with an
untrusted subscript or expansion, a brace list with a quoted or expanded part
(`{x,'a b'}`) or one that makes an option word (`bash {-c,}`), an option held in a
variable (`o=-c; bash $o`), `[[` after a redirect, `(` before a backslash-newline, `@(` in
ksh text, zsh `$=x`/`$~x`/`=cmd` and zsh `-o` names beyond pipefail, errexit, nounset and
xtrace, assigning `BASHOPTS` or
`SHELLOPTS`, a
function definition with several names (also behind a wrapper), assigning `CDPATH`, `PS4`
(or `PS0`-`PS2`, `PROMPT_COMMAND`), `BASH_ENV` or `ZDOTDIR`, a `--rcfile`/`--init-file`
file that is not a trusted script, and a login or interactive shell (`-l`, `-i`) after
`HOME` may be assigned (also by `source` or `read`). A script
run by a shell or by its path must be inside the repo, tracked by git and not written by the
same check; a script that does not exist yet and that the check does not write is not
dangerous (the run just fails, so a red check stays a plain FAIL), but once the file exists
untracked the check is BLOCKED. A variable is trusted only after an unconditional top-level
assignment (or later in the same `&&` chain). Inside `-c` text and a shell's heredoc or
here-string only an exported variable counts (`export d=build; …`, or the prefix form
`d=build bash -c '…'`). `uv run` is a wrapper: the command after its options is gated, an
unknown option is BLOCKED. A `grep` pattern, quoted text and
quoted-heredoc data are never scanned. What the gate cannot read the way bash would (`$'…'`,
`{1..3}`, a command word that is a variable, `function`, unknown wrapper options) fails
closed. A match is not run: `ID=BLOCKED` with the reason, exit 3 (also in `--red`); `lint`
warns early. The owner approves one exact command in a terminal: `prd.py approve-check <prd>
[--id ID] [--root R]` (sha256 of the command in `<git common dir>/pa-approved-checks.json`;
editing the command voids it). The terminal rule stops accidental approval and an agent's
plain CLI call, not a determined process. Prefer a check that needs no approval: a
`d=$(mktemp -d)` dir for scratch, a local clone (`git clone -q . $d/r`) instead of the
network. It stops accidents; it is not a sandbox against a hostile author. Stated limits (not inspected; they pass unless another rule blocks them): interpreter code (`python3 -c`, a python heredoc, `node -e`, `perl -e`); `docker`; `tar -C` and `unzip -d` targets; `make` and `npm run` targets; the contents of a trusted tracked in-repo script; a script that some program other than the listed writers creates during the check (`tar`, `git apply`, python); simple brace lists `{a,b}` (each alternative is checked, nothing more); installers and wrappers beyond the listed ones; shell text crafted to differ from the gate's parse (functions called later, an option-looking word a program reads as a path).

## Class and risk

| Class | When |
|-------|------|
| S | up to 3 files, a pattern to copy, mechanical checks |
| M | one familiar module; the checks are commands |
| L | new subsystem, numeric threshold, migration, concurrency, or several modules |
| X | experiment or unclear cause |

Risk: **high** = auth, payments, migrations, public API, concurrency, data loss, or a core command of
this framework; **medium** = behaviour visible to users without those; **low** = docs, config,
mechanical refactor.

## Naming & Storage

- **File**: `NNN_kebab-slug.md` in `product/prd/`. The number comes from
  `python3 tools/pa/prd.py next-id` — plain consecutive integers, never a letter suffix.
- **`id`** matches the number: file `040_*.md` → `id: PRD-040`.
- **Status lifecycle**: `draft` (authored) → `ready` (passed validation, escalations resolved) →
  `building` (an executor started) → `review` (finished on its branch, waits for review before
  landing; only for `risk: medium` or `high`) → `shipped`. Move with `python3 tools/pa/prd.py status <prd> <new>`.
- **While `building`**: the PRD may get dated notes `[YYYY-MM-DD: …]` and `## Progress` updates.
- **After `shipped` the file is frozen** (the pre-commit hook blocks edits). A behaviour change is a
  new PRD with `fixes: [N]`. The only later addition is dated evidence of manual checks, appended at
  the end under `## After ship`.

## Writing Executable Acceptance Criteria

Every criterion is a GIVEN/WHEN/THEN sentence (`ac`) **paired with a concrete way to verify it**
(`cmd`, or `manual` when no command can prove it).

| Component | Purpose | Example |
|-----------|---------|---------|
| **GIVEN** | Starting state | "I am logged in as admin" |
| **WHEN** | Action taken | "I click delete" |
| **THEN** | Expected outcome | "item is removed from the list" |
| **cmd / manual** | The check that proves it | `npm test -- delete.spec` / "reload page, row absent" |

Rules:
- **Disagreement test**: if two people (or two agents) could disagree whether it passed, it is not done — sharpen it.
- **No subjective adjectives**: replace "fast" / "clean" / "robust" with a threshold ("p95 < 200ms").
- **Include error cases**: one outcome per criterion; cover the unhappy path (empty input, permission denied, duplicates).
- **Anchor every grep** in a `cmd`: `^`-anchor headings, scope patterns so they cannot match
  innocent prose, and run `verify --red` against the PRISTINE tree — each `new` check must fail
  before the work and pass after (spec-drift-dry-run rule).
- **Removal PRDs sweep user-scope mirrors**: a PRD that DELETES an agent/command/skill must include a
  check sweeping the user-scope copies of the removed artifact (`~/.claude/agents`, `~/.claude/commands`, `~/.claude/skills`, and any mirror directory the install tool writes) — repo-scoped
  greps cannot see $HOME, and stale mirror copies stay dispatchable (user-scope-mirror-sweep rule).

## Authoring Steps

1. Review documentation (CLAUDE.md, DESIGN_SYSTEM.md, etc.) and analyze the relevant codebase
2. Context for Execution: exact files to touch + patterns to reuse (verified to exist), assumptions
3. Checks: one GIVEN/WHEN/THEN per criterion with a `cmd` (or `manual`), plus guards for build/tests/lint
4. Tests first: name the tests or checks that are written and run red before implementation
5. Escalation scan: material ambiguities with no safe default → [NEEDS CLARIFICATION] rows (max 5,
   each with Ask target + Default-if-unanswered); everything else → Assumptions
6. Frontmatter: `class`, `risk` (rubrics above), `needs`, `fixes`, `touch`; decomposition gate (below)
7. Bias audit (cognitive-bias-detector) on the assumptions and defaults you chose
8. Run `python3 tools/pa/prd.py lint <prd>` and `python3 tools/pa/prd.py verify <prd> --red`

### Refinement questions (feed the sections above)

Before finalizing, resolve: current workaround (→ Why), minimum viable version (→ scope /
Decomposition), what would make this a failure (→ Checks), edge-case users and
unhappy paths (→ Checks), rollback plan (→ a check or a manual step).

## Checks — why they replace a prose checklist

An agent stops when the work *looks* done; without a check it can run, "looks done" is the only
signal it has. The checks block gives every Definition-of-Done item a **real command with a boolean**
that only a genuine run can flip — and a script, not a model, runs it. This is the single
highest-leverage lever for one-shot completion — more than any amount of narrative. Self-report
("tests pass ✅" with no run) is not acceptance.

## Escalation — Ask vs. Assume

Models default to guessing rather than asking, so escalation must be **bounded and deliberate**:

- **Blocking (goes in the table)**: material ambiguity with more than one reasonable reading and
  **no safe default** (scope, data-loss, security, external contract). Max 5. Each names an **Ask**
  target — `operator` (the human) or `orchestrator` (the dispatching agent) — and a **Default if
  unanswered** so work is never blocked forever.
- **Non-blocking (goes in Assumptions)**: everything with a reasonable default. Record the default
  and proceed — do not stop the run for it.
- An **empty** Open Questions table is the goal, not a defect: it means nothing material is unresolved.

## Decomposition Gate — one PRD, one run

A PRD must be completable in a single agent run. **Upper bound** — split into consecutive numbers
linked by `needs` **before** building when any of these is exceeded:

- more than **~5 files**, OR
- more than **2 architectural layers**, OR
- more than **2 independent decision points**.

Exceeding it on purpose is allowed when the parts must land together; say why in `## Decomposition`.

**Lower bound** — do not open a PRD for a change that touches one place another queued PRD already
touches: fold it into that PRD while it is `draft` or `ready`. A session costs 13–25 thousand prefix
tokens before it reads anything (measured).

Oversized specs are the dominant cause of multi-pass rework — a right-sized task beats a richer spec.
Splitting is not an afterthought table; it happens at authoring time, before `/ship`.

## Out of Scope: Inclusion Rules

The `## Out of Scope` section communicates **scope decisions**, not status quo. Every item must answer: "Why might a reasonable reader assume this is in-scope, and why is it not?"

### Include (valid items)

| Type | Example |
|------|---------|
| **In-scope-adjacent** | "Multi-tenant support — single-tenant only for v1" (reader might assume both) |
| **Deferred** | "Native mobile OAuth — web redirect first, native later" |
| **Explicitly excluded** | "Custom branding per workspace — fixed brand for MVP" (was discussed, dropped) |
| **Bounded constraint** | "Migrating existing OAuth users — only new sign-ups for this PRD" |

### Exclude (anti-patterns — DO NOT write these)

Do NOT list items that describe **status quo** — things that are already correct, unchanged, or work fine. They add noise and obscure real boundaries.

Anti-pattern markers (red flags):
- `(already correct)` / `already works` / `already richer` / `already implemented`
- `unchanged` / `untouched` / `preserved`
- `as-is` / `remains the same` / `stays as-is`
- `no change needed` / `works correctly` / `currently works`
- `not affected` / `out of the critical path`

| Anti-pattern (BAD) | Why it's noise |
|--------------------|----------------|
| "No changes to GATE 1 in /ship — GATE 1 remains as-is" | Status quo — nobody proposed changing it |
| "No changes to prd-template format — already richer than plan mode" | Justifies absence of work, not a scope decision |
| "Skills run on Sonnet and are not affected" | Describes external fact, not exclusion |
| "Directory layout, naming conventions unchanged" | Default state — would need to be IN scope to mention it |

### The Test (apply to every Out of Scope item)

Ask:
1. Did anyone in the conversation actually propose this as in-scope? (No → exclude)
2. Would a reader unfamiliar with the context plausibly think this is in-scope? (No → exclude)
3. Does the item describe what we're choosing NOT to do, vs. what already isn't being done? (Latter → exclude)

If unsure → omit. Empty `Out of Scope` is better than a noisy one.

## Section Reference

| Section | Required | Note |
|---------|----------|------|
| Frontmatter (`id`/`status`/`class`/`type`/`risk`/`needs`/`fixes`/`touch`/`created`) | **Always** | Machine-read; `prd.py lint` enforces |
| Why | **Always** | ≤5 lines, for a cold human reader |
| Context for Execution | **Always** | Self-contained — files, patterns, assumptions |
| Tests first | **Always** | What is written and run red before implementation |
| Open Questions / Escalation | **Always** (may be empty) | Cap 5; each blocker has Ask + Default |
| Checks | **Always** | One JSON block; run by `prd.py verify`, no self-report |
| Out of Scope | Recommended | Deliberate exclusions only — see Inclusion Rules |
| Decomposition | **Always** | Declares one-run scope; split if oversized |
| Dependencies / References | As needed | Prereqs + the H-NNN / think spec it implements |
| Progress | While `building` | ≤5 lines: done / in work / next |
| After ship | Only after `shipped` | Dated evidence of manual checks, appended at the end |

## Brief Example

````markdown
---
id: PRD-041
status: draft
class: M
type: feature
risk: high
needs: [40]
fixes: []
touch: [src/auth/login.tsx, src/auth/oauth.ts, src/auth/__tests__/]
created: 2026-12-08
---

# Add "Sign in with Google" button

## Why
- Trigger: 34% of sign-ups abandon at the email/password form.
- Problem: no passwordless option; returning users forget which email they used.
- Done looks like: a working Google button on /login that creates or links an account.

## Context for Execution
- **Touch**: `src/auth/login.tsx` — renders the email/password form; add the OAuth button here.
- **Reuse**: `src/auth/oauth.ts:startOAuth` — existing OAuth initiator (used by GitHub login).
- **Assumptions about current state**: `GOOGLE_CLIENT_ID` is already in env (verified in `.env.example`).

## Tests first
`src/auth/__tests__/login.oauth.spec.ts` and `oauth.link.spec.ts`, committed red as
`test: google sign-in contract (PRD-041)` before any change to `login.tsx`.

## Open Questions / Escalation
| # | [NEEDS CLARIFICATION] question | Ask | Default if unanswered |
|---|--------------------------------|-----|------------------------|
| Q1 | Link Google to an existing account by matching email, or always create new? | operator | Match by verified email; never silently create a duplicate |

## Checks
```json
{"checks": [
 {"id": "AC1", "ac": "GIVEN /login WHEN I click Sign in with Google THEN the OAuth flow starts", "cmd": "npm test -- login.oauth.spec"},
 {"id": "AC2", "ac": "GIVEN a completed OAuth WHEN redirected back THEN I land on /dashboard logged in", "manual": "complete the flow with a test account"},
 {"id": "AC3", "ac": "GIVEN a new Google user WHEN OAuth completes twice THEN exactly one account exists (unhappy path)", "cmd": "npm test -- oauth.link.spec"},
 {"id": "G1", "kind": "guard", "ac": "the build stays green", "cmd": "bun run build"},
 {"id": "G2", "kind": "guard", "ac": "lint and types stay green", "cmd": "bun run lint"}
]}
```

## Out of Scope
- Native mobile OAuth — web redirect first, native later (reader might assume both).

## Decomposition
3 paths / 1 layer. Single run.

## Dependencies / References
- Needs PRD-040: the session cookie refresh the redirect relies on.
- Implements: H-003 (passwordless sign-up hypothesis)
````
