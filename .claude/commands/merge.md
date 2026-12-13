---
description: "Safe merge from worktree session to the landing target — rebase + ff-only with conflict resolution"
disable-model-invocation: true
allowed-tools: Bash, Read, Grep, Glob, Edit
argument-hint: "[--hierarchical target-branch]"
---

# /merge — Safe Worktree Merge

Merge current worktree branch into the landing target (`main` by default) using rebase + fast-forward-only.
Prevents silent overwrites from parallel sessions.

## Pre-flight Checks

Run these checks BEFORE anything else:

```bash
# 1. Confirm we're in a worktree (not the main repo)
WORKTREE_INFO="$(git worktree list --porcelain | head -20)"
CURRENT_DIR="$(pwd)"
MAIN_WORKTREE="$(echo "$WORKTREE_INFO" | head -1 | sed 's/worktree //')"

if [ "$CURRENT_DIR" = "$MAIN_WORKTREE" ]; then
  echo "ERROR: You are in the main repo, not a worktree. /merge only works inside a worktree session."
  exit 1
fi

# 2. Get current branch name
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
echo "Current branch: $BRANCH"

# 3. Get target branch: --hierarchical <branch>, else landing.target from the config, else main
HIERARCHICAL=""   # set to the branch given after --hierarchical
CONFIGURED="$(python3 -c 'import json;print(json.load(open(".poweragents/config.json"))["landing"]["target"])' 2>/dev/null)"
TARGET="${HIERARCHICAL:-${CONFIGURED:-main}}"
echo "Target branch: $TARGET"

# 4. Check for uncommitted changes
if [ -n "$(git status --porcelain)" ]; then
  echo "WARNING: Uncommitted changes detected. Commit or stash before merging."
  git status --short
  exit 1
fi
```

**If any check fails — STOP and tell the user what to fix.**

## Parse Arguments

| Input | Effect |
|-------|--------|
| (no args) | Merge into `landing.target` from `.poweragents/config.json`; file or key absent → `main` |
| `--hierarchical dev` | Merge into `dev`, overriding the default |

## Step 1: Gather Context

Before merging, understand what this session did:

```bash
# What commits are on this branch but not on target?
echo "=== Commits to merge ==="
git log --oneline $TARGET..HEAD

# What files were changed?
echo "=== Files changed ==="
git diff --name-only $TARGET..HEAD

# How many commits ahead?
AHEAD=$(git rev-list --count $TARGET..HEAD)
echo "Commits ahead of $TARGET: $AHEAD"
```

If `$AHEAD` is 0 — nothing to merge. Tell user and stop.

## Step 2: Pre-check Merge Feasibility

```bash
# Dry-run: would the merge succeed?
git merge-tree --write-tree $TARGET HEAD 2>&1
MERGE_CHECK=$?
```

- Exit code 0 → clean merge, proceed
- Exit code 1 → conflicts exist, warn user before proceeding

If conflicts detected, show the conflicting files and ask:
```
Conflicts detected in N files. I'll resolve them using the context of this session's work.
Proceed? (Enter to continue, or list specific resolution preferences)
```

## Step 3: Rebase onto Target

```bash
# Switch to target to ensure it's up to date
cd "$(git worktree list --porcelain | head -1 | sed 's/worktree //')"

# Return to worktree and rebase
cd "$CURRENT_DIR"
git rebase $TARGET
```

### If Rebase Conflicts

When `git rebase` stops with conflicts:

1. **Read the conflict markers** in each conflicting file
2. **Resolve using session context:** This session's changes are the "incoming" side. Preserve this session's intent while incorporating the target branch's changes.
3. **Resolution priority:**
   - If this session intentionally modified a section → keep this session's version
   - If target branch added NEW code that this session didn't touch → keep target's addition
   - If both sides modified the same logic → combine intelligently, preserving both intents
4. After resolving each file:
   ```bash
   git add <resolved-file>
   ```
5. Continue rebase:
   ```bash
   git rebase --continue
   ```
6. If a conflict is truly irresolvable → abort and ask user:
   ```bash
   git rebase --abort
   echo "Cannot auto-resolve conflict in [file]. Need your input."
   ```

## Step 4: Fast-Forward Merge

After successful rebase, merge into target:

```bash
# Go to main repo
MAIN_REPO="$(git worktree list --porcelain | head -1 | sed 's/worktree //')"
cd "$MAIN_REPO"

# Fast-forward merge (SAFE — cannot overwrite)
git checkout $TARGET
BEFORE="$(git rev-parse $TARGET)"
git merge --ff-only $BRANCH
```

`--ff-only` guarantees: if target moved since rebase (shouldn't happen, but safety net), merge refuses instead of silently overwriting.

**If `--ff-only` fails:**
```bash
# Target moved between rebase and merge — re-rebase
cd "$CURRENT_DIR"
git rebase $TARGET
cd "$MAIN_REPO"
git checkout $TARGET
git merge --ff-only $BRANCH
```

If it fails again, stop and ask user.

**Journal the landing** (after a successful merge): `N` is the PRD the branch belongs to — `python3 $PA/trace.py which $TARGET --base $BEFORE` (`PA="$MAIN_REPO/tools/pa"`) prints its id from the `(PRD-N)` tag or the journal (a `public` project has no tags; a `trace: local` worktree has no `tools/pa/`, so always the main repo's copy). One id → run, in the main repo:

```bash
python3 $PA/trace.py record --prd N --range "$BEFORE..$TARGET" --src ship --landed
```

Several ids: record nothing and tell the user. No `trace.py` in the main repo: skip (not a PowerAgents project).

The journal lives in the git common dir, outside the work tree: nothing to commit. No PRD → skip.

## Step 5: Report (NO cleanup here)

**DO NOT remove the worktree or delete the branch.** This session is running inside the worktree — deleting it would break the shell (ENOENT on /bin/sh). Cleanup happens later, from a separate session at push time (the "Safe Cleanup Procedure" of the `using-git-worktrees` skill).

```markdown
## Merged!

**Branch:** `[branch name]` → `[target]`
**Commits merged:** [N]
**Conflicts resolved:** [N or "none"]
**Files changed:** [count]

**Worktree:** NOT cleaned up (you're still in it)

### Next steps
1. Close this session (`exit` or Ctrl+C)
2. Continue other worktree sessions
3. When all sessions done, open a clean session and push:
   ```
   cd [main repo]
   claude
   > git push origin [target]
   ```
   Before the push, run the "Safe Cleanup Procedure" of the `using-git-worktrees` skill
   (copy artifacts, then `git worktree remove`); the optional hook in `scripts/hooks/` does
   it on `git push`.
```

## Safety Guarantees

| Mechanism | What it prevents |
|-----------|-----------------|
| `git rebase $TARGET` | Forces this branch to incorporate ALL changes already on target |
| `--ff-only` | Refuses merge if it would create a merge commit (prevents silent overwrites) |
| Pre-check with `merge-tree` | Warns about conflicts before starting |
| Uncommitted changes check | Prevents dirty state from entering merge |
| Worktree-only guard | Prevents running in main repo (which would be pointless) |
