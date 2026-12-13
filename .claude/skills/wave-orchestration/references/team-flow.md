# Team flow: landing policies, a day branch, promote, claim

Read when a wave runs in a shared repository, when the owner works on a personal branch, or when PRDs must be moved to a shared branch.

## Who lands
Routing (`tools/pa/routing.json` → `verify`) gives every PRD a landing branch, named in the executor's prompt:

| Risk | verify | Mode `ff` | Mode `pr` |
|------|--------|-----------|-----------|
| low | checks | `self`: the executor sets `shipped` and fast-forwards the target | `pr`: pull request; the controller merges it when CI is green |
| medium, high | evaluator | `review`: the executor stops at status `review`; the controller's gate lands | `pr`: the same gate, then CI, then merge |

The gate runs once per tick, for one PRD:
1. The executor's worktree must be clean and at the branch head (the gate checks and lands commits, never a working tree); otherwise a fix round that needs no commit: the gate runs again once the session is idle and the tree is clean. Mechanical: `prd.py verify` (the checks as on the target), the config `checks` and `evidence.py pack` in a throwaway checkout of that head (`<id>-check`, with `worktree.copy` and `worktree.setup`), so neither what the checks write nor the executor's ignored files decide anything. Red → the findings go back to the executor (`fix_round`).
2. Evaluator session: a detached worktree `<worktree.dir>/<id>-review`, profile `review` (no Edit), the evaluator's model (Fable; S/M effort medium, L/X high), prompt `tools/pa/templates/reviewer-prompt.md`. The reviewer writes only `<review worktree>/.pa-reviews/<id>.json` (`{nonce, verdict, findings}`; a reserved name the controller creates, outside `.git`, a protected directory for Claude Code; with a Bash heredoc, since Edit is off; executors' file tools are denied every `*-review` worktree), the nonce coming from its prompt alone (cli launcher: through stdin). The controller reads it, records what else the review worktree held (`git status --porcelain`) and removes it. Nothing starts or is judged while a usage limit is active.
3. `PROCEED` counts only while the branch head and the clean worktree are what the reviewer saw (else `stale`, the gate runs again) → the controller sets `shipped`, commits `chore: PRD-N shipped (PRD-N)` and lands (mode `ff`: rebase if the target moved, the mechanical step again if it did — once more if the target moved during it — then `merge --ff-only` of that commit id; mode `pr`: the pull request must target the landing target, CI green ("no checks" after checks were once seen = pending), a clean worktree (else a fix round; a shipped commit that fails → `NEEDS HUMAN`), push, `forge.merge` bound to the head commit (a refusal → `NEEDS HUMAN`), or the label `ready-for-human` when `auto_merge` is false). `FIX` → a fix round. `BLOCKED`, a third failing round (`max_fix_rounds: 2`), or a missing verdict twice → `NEEDS HUMAN` with an inbox entry; nothing is merged. `relaunch <id>` starts over.

## Solo and team side by side
| | Solo | Team |
|--|------|------|
| `landing.mode` | `ff` | `pr` |
| target | `main`, or a day branch | the shared DEV branch, or a day branch |
| who merges | the executor (low) / the controller (gate) | the forge, called by the controller |
| `claim.strategy` | `none` | `git` or `command`, set by hand: the shipped configs pin `none` (unset means `git` in mode `pr` with an `origin`) |
| `forge` | not called | `gh` (`fake` in tests) |

Mode `pr` reads PRDs from `origin/<target>` after `git fetch`; a PRD has landed when its tagged commit and `status: shipped` are there.

## The day branch, end to end
1. Morning: `python3 tools/pa/wave.py branch start` creates `day/<date>` from `promote.to` and writes it as `landing.target` into `.poweragents/config.local.json` (git-ignored through `.git/info/exclude`), so the shared config never carries a teammate's branch. Mode `ff`: `git switch day/<date>` in the main checkout.
2. Day: `tick` launches PRDs in worktrees grown from the day branch; they land on it (`self` or the gate).
3. Evening, everything: `wave.py promote --all` — the day branch to `promote.to` as one fast-forward (`promote.mode: ff`) or one pull request (`pr`). Refused when `promote.to` moved: rebase the day branch first.
4. Or only some PRDs: `wave.py promote --prd 41 43` — a new branch `promote/<stamp>-…` from `promote.to`; the commits tagged `(PRD-41)`, `(PRD-43)` are cherry-picked in landing order (`--no-commit`; the PRD file is taken whole from the day branch, because it may have been authored or claimed there by untagged commits; then committed with the original subject); `prd.py verify` for those PRDs; then the same fast-forward or pull request.
   - An untagged commit inside a chosen PRD's range stops the promotion and is named.
   - A PRD whose `needs` are neither chosen nor `shipped` on `promote.to` is refused with the missing ids.
   - A cherry-pick conflict outside the PRD file stops, names the PRD and leaves the branch and its worktree for the owner.
5. The day branch is not rebased automatically; `promote` prints `git rebase <promote.to>` for the owner.

`promote.to` is never a release branch by default: an automatic merge after a model's verdict is acceptable into a working or DEV branch only.

## PRD numbers in a team
`prd.py next-id` reads the PRD directory on disk: `git fetch` and rebase the working copy onto the shared branch first. Two people can still take the same number: `prd.py lint` (whole directory) reports the duplicate id, and the later author renumbers (file name and `id:`) before the merge.

## Claim: who builds a PRD
`tick` claims a PRD right before launching it; `wave.py claim <id>` does it by hand. A PRD whose `owner:` is someone else is never eligible.
- `none` — solo; nothing is written.
- `git` — `git fetch`, set `status: building` and `owner: <git user.name>` in the PRD on the target, commit `chore: claim PRD-N (PRD-N)`, push. A rejected push means someone moved first: fetch again; if the PRD is now `building` with another owner → `claim_lost`, skipped; rejected twice for another reason → a `note`, retried next tick; on 3 ticks in a row → `held`. A PRD `building` with your own `owner`, claimed in this clone's journal and without a session (a launch that failed after the claim) is eligible again after `release`; another clone with the same `user.name` never takes it. The executor keeps that owner.
- `command` — any shell line with `{id}` (three digits), `{user}`, `{status}` (`building`); exit 0 = claimed, anything else = `claim_lost` (the PRD shows as `taken` until `release <id>`). This is the door for an external tracker (Jira, Linear, GitHub Projects): the command must set the issue's state and assignee atomically and fail when someone else already holds it. No tracker is integrated.

## Claude Approvals (optional, not wired in)
On GitHub with a Team or Enterprise plan, Claude Approvals can add a review gate for low-risk pull requests. It cannot run tests and bills the organisation (research `checks/RESULTS.md`, check 2), so it never replaces the controller's mechanical gate; configure it in the repository by hand if wanted.

## Events
`review_started`, `review_verdict` (`PROCEED | FIX | BLOCKED | none`), `fix_round`, `needs_human`, `promoted` (prd 0, with `prds`), `claimed`, `claim_lost`.
