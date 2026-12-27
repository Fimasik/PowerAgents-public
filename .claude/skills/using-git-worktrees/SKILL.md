---
name: using-git-worktrees
description: Use when starting feature work that needs isolation from current workspace. Covers Agent tool worktree isolation (primary) and manual git worktrees (secondary).
---

# Using Git Worktrees

> "Isolated workspaces prevent WIP contamination and enable true parallel development"

## Method 1: Agent Worktree Isolation (PRIMARY)

Claude Code's Agent tool supports `isolation: "worktree"` which gives each agent an isolated copy of the repository. This is the primary method for parallel development in PowerAgents.

### Syntax

```
Agent tool call:
  subagent_type: [agent-type]
  isolation: "worktree"
  description: "[task description]"
  prompt: "[full prompt]"
```

The agent works on an isolated git worktree. If it makes changes, the result includes the **worktree path** and **branch name**. If no changes are made, the worktree is auto-cleaned.

### When to Use

| Situation | Use Worktree? | Rationale |
|-----------|---------------|-----------|
| Parallel tasks with file overlap | YES | Eliminates merge conflicts during work |
| Speculative changes (try N approaches, pick best) | YES | Discard losers for free |
| Safe rollback needed (simplification, refactoring) | YES | Discard if quality drops |
| Conflicting bug fixes in `/ship` (batch fix) | YES | Merge after completion |
| Read-only agents (research, review, analysis) | NO | No files modified — no conflict possible |
| Single sequential task | NO | Overhead not justified |
| Tasks with data dependencies (output feeds input) | NO | Stale data in isolated copy |
| Only 2 tasks with no file overlap | NO | Standard parallel is cheaper |

### Result Handling

After an agent with `isolation: "worktree"` completes:

| Agent Result | Action |
|--------------|--------|
| Changes made, quality good | Merge worktree branch into working tree |
| Changes made, quality bad | Discard — worktree auto-cleans (zero effort) |
| No changes made | Auto-cleaned, nothing to do |

### Merge Workflow

After all worktree agents complete, merge sequentially:

```bash
# 1. Create integration branch
git checkout -b integrate-$(date +%s)

# 2. For each worktree branch (in order of importance):
git merge worktree-branch-1
# If clean → continue
# If conflict → resolve manually

git merge worktree-branch-2
# Repeat...

# 3. After all merged, verify
bun run build && bun run test

# 4. If verify fails, identify failing branch
git bisect start HEAD integrate-base
# Or: exclude last branch, re-merge, re-test
```

### Limitations

- `isolation: "worktree"` exists ONLY on the Agent tool, NOT the Task tool
- The main conversation must orchestrate Agent tool calls directly
- Each worktree is a full copy — disk-intensive for large repos
- Worktree agents cannot see each other's changes (by design)

---

## Method 2: Manual Worktrees (SECONDARY)

For human developer use cases — feature isolation, hotfixes, code review checkouts.

### When to Use

| Situation | Use Manual Worktree? | Alternative |
|-----------|---------------------|-------------|
| Starting new feature while other work is WIP | YES | — |
| Hotfix needed while mid-feature | YES | `git stash` (risky for complex WIP) |
| Code review requiring checkout | YES | `gh pr checkout` (same result) |
| Quick one-line fix | NO | Stash is enough |
| Continuing existing work | NO | Same directory |
| Switching between 2 long-running features | YES | Avoids constant stash/unstash |

### Complete Workflow

#### Creating a Worktree

```bash
# Step 1: Verify clean state (or know what you're leaving)
git status
git worktree list

# Step 2: Create worktree for a NEW branch
git worktree add ~/worktrees/[project]/[branch-name] -b [branch-name]

# Step 3: OR create worktree for an EXISTING branch
git worktree add ~/worktrees/[project]/[branch-name] [branch-name]

# Step 4: Navigate to worktree
cd ~/worktrees/[project]/[branch-name]

# Step 5: Install dependencies (each worktree has its own node_modules)
npm install   # or: bun install

# Step 6: Verify the worktree is functional
bun run build  # or: npm run build
```

#### Working in a Worktree

```bash
# All git commands work normally — commits go to the worktree's branch
git add <the files you changed>   # never git add . / -A / -u
git commit -m "feat: implement feature X"
git push -u origin [branch-name]

# You can switch between main repo and worktree freely
cd ~/Projects/[project]          # main repo
cd ~/worktrees/[project]/[branch] # worktree
```

#### Completing Work in a Worktree

**Cleanup happens at push time, not at merge time.** See [Safe Cleanup Procedure](#safe-cleanup-procedure) below for the full check (gitignored-untracked artifacts) — `git worktree remove` without `--force` silently deletes them.

```bash
# Step 1: Verify all work is committed and pushed
cd ~/worktrees/[project]/[branch-name]
git status                              # Should be clean
git log origin/[branch-name]..HEAD      # Should show 0 unpushed commits

# Step 2: Create PR if needed
gh pr create --title "..." --body "..."

# Step 3: Merge (if not using PR) — DO NOT cleanup yet
cd ~/Projects/[project]                 # Go back to main repo
git merge [branch-name]                 # Merge the feature branch

# Step 4: Defer cleanup until push time
# At push time, run the Safe Cleanup Procedure (next section), then push.
```

#### Safe Cleanup Procedure

**Run this at push time, not at merge time.** `git worktree remove` (without `--force`) blocks only on modified *tracked* files — untracked files in *gitignored* paths (`product/`, `.claude/worktrees/`, local-only PRDs, runbooks, review notes, pizdej reports, session journals, plans) are deleted **silently**. This has caused real data loss in past sessions.

##### Option A: Manual (default)

```bash
WT=~/worktrees/[project]/[branch-name]
BRANCH=[branch-name]
PROJECT_ROOT=~/Projects/[project]

# Step 1: Inspect ALL untracked files, including gitignored ones
git -C "$WT" status --short -uall

# Step 2: Spot-check known-gitignored artifact directories
find "$WT/product" -type f 2>/dev/null         # PRDs, runbooks, review, sessions
find "$WT/.claude/worktrees" -type f 2>/dev/null  # nested worktrees (rare)

# Step 3: If any local-only artifacts exist, copy them to main repo BEFORE remove
# Example (adapt paths to what step 1/2 reported):
#   mkdir -p "$PROJECT_ROOT/product/runbooks"
#   cp -rn "$WT/product/runbooks/." "$PROJECT_ROOT/product/runbooks/"
#   cp -rn "$WT/product/review/." "$PROJECT_ROOT/product/review/"
#   cp -rn "$WT/product/sessions/." "$PROJECT_ROOT/product/sessions/"

# Step 4: Cleanup AFTER artifacts are copied
cd "$PROJECT_ROOT"
git worktree remove "$WT"
git branch -d "$BRANCH"
git worktree prune                      # Remove any now-stale admin entries

# Step 5: Push
git push origin main
```

##### Option B: Hook (optional)

The repo ships the same steps as a hook: `scripts/hooks/cleanup-worktrees.sh`. Install it by the steps in `scripts/hooks/README.md` (copy to `~/.claude/hooks/`, `chmod +x`, register as a `PreToolUse` hook with matcher `Bash` in `~/.claude/settings.json`); then `git push` triggers cleanup automatically. The hook:

1. Filters merged worktrees on auto-managed branches (`worktree-*`, `ship/*`, `session/*`, and PRD session branches `prd/*`, `wave/*`, `AI/prd-*` only when `tools/pa/cleanup.py hook-take` allows: no pending wave-controller cleanup, a commit made on the branch, no process working in it).
2. Copies untracked artifacts to the main repo without overwriting: with `tools/pa/cleanup.py`, its `cleanup.keep_dirs` (a failed copy keeps the worktree); otherwise `product/runbooks`, `product/review`, `product/sessions`, `product/plans`, `product/think`, `product/UAT`, `product/ai_tasks` with `cp -rn`.
3. Runs `git worktree remove` (NOT `rm -rf`) — modified tracked files block removal and surface as `SKIPPED` in the log/output.
4. Deletes merged branches matching the same patterns.
5. Logs every action to `<main_repo>/.claude/logs/worktree-cleanup.log`.

```bash
# That's it — just push from a clean session in main repo:
cd ~/Projects/[project]
git push origin main
# Hook output appears as additionalContext: "Worktree pre-push cleanup: removed=N ..."
```

If the hook reports `SKIPPED N worktree(s) with modified tracked files`, investigate before forcing — those worktrees have uncommitted work.

**Never** chain `git worktree remove` directly after a merge in an automated flow — make it an explicit, post-inspection step, or the optional hook. The `/ship` Commit Phase intentionally stops at merge for this reason.

#### Handling Abandoned Worktrees

```bash
# If you deleted the worktree directory manually (not via git)
git worktree prune

# If worktree has uncommitted changes you want to keep
cd ~/worktrees/[project]/[branch-name]
git stash
cd ~/Projects/[project]
git worktree remove ~/worktrees/[project]/[branch-name]
# Stash is accessible from main repo: git stash list

# If worktree has uncommitted changes you want to discard
git worktree remove --force ~/worktrees/[project]/[branch-name]
```

### Naming Convention

| Pattern | Use For | Example |
|---------|---------|---------|
| `feature-[name]` | New features | `feature-auth-flow` |
| `hotfix-[name]` | Urgent fixes | `hotfix-login-crash` |
| `bugfix-[name]` | Regular bug fixes | `bugfix-date-parsing` |
| `review-[pr-number]` | Code review checkouts | `review-142` |
| `experiment-[name]` | Try-and-discard work | `experiment-new-orm` |

### Safety Checks

Before creating:
```bash
git status                              # Current state
git worktree list                       # Existing worktrees
git branch -a | grep [branch-name]      # Branch doesn't already exist
```

Before removing (full procedure → [Safe Cleanup Procedure](#safe-cleanup-procedure)):
```bash
cd ~/worktrees/[project]/[branch-name]
git status                              # Uncommitted tracked changes?
git status --short -uall                # ALL untracked, including gitignored
git log origin/[branch-name]..HEAD      # Unpushed commits?
find product -type f 2>/dev/null        # Local-only artifacts (gitignored dirs)?
```

If `status -uall` or `find` lists local-only artifacts (PRDs, runbooks, review notes, sessions), **copy them to the main repo first** — `git worktree remove` deletes them silently because they live in gitignored paths. Cleanup is a push-time step, not a merge-time step.

### Common Issues

| Issue | Cause | Solution |
|-------|-------|----------|
| "already checked out" | Branch is in another worktree | `git worktree list` → use existing or remove first |
| Dependencies out of sync | Each worktree has own `node_modules` | Run `npm install` / `bun install` in new worktree |
| Stale worktree reference | Directory deleted manually | `git worktree prune` |
| Build fails in worktree | Missing env vars or config | Copy `.env` and config files to worktree |
| IDE shows wrong files | IDE opened main repo, not worktree | Open worktree directory as separate project |
| Lock file conflicts | Two worktrees running `npm install` simultaneously | Install sequentially, not in parallel |

---

## Quick Reference

```markdown
## Agent Worktree (Primary)

Agent tool + isolation: "worktree" → isolated copy → merge or discard

## Manual Worktree (Secondary)

git worktree add [path] -b [branch]    # Create with new branch
git worktree add [path] [branch]       # Create from existing branch
git worktree list                       # List all worktrees
git worktree remove [path]              # Clean up
git worktree prune                      # Remove stale refs
```

## Decision Matrix

```
Need isolation?
├── For AI agents → Method 1 (Agent isolation: "worktree")
├── For human dev work → Method 2 (Manual worktrees)
└── For read-only work → Neither (no isolation needed)
```
