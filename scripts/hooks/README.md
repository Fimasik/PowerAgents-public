# Optional hooks

Nothing here is installed by default. The default worktree cleanup is the manual
"Safe Cleanup Procedure" in the `using-git-worktrees` skill.

## cleanup-worktrees.sh

A Claude Code `PreToolUse` hook that cleans up merged worktrees right before a `git push`
the agent runs.

What it does:

1. Runs only for a Bash command that contains `git push`; anything else exits at once.
2. In a repo with a `production` branch it runs only on a push to `production` (or with
   `CLEANUP_WORKTREES_FORCE=1`); in a repo without one, on every push.
3. Takes worktrees on auto-managed branches (`worktree-*`, `ship/*`, `session/*`) that are
   merged into the target (`main`, else `master`, else `develop`). Other branches are never
   touched; an unmerged one is kept.
4. Copies untracked artifacts from `product/{runbooks,review,sessions,plans,think,UAT,ai_tasks}`
   into the main checkout with `cp -rn` (never overwrites a main-checkout file).
5. Removes the worktree with `git worktree remove` and deletes the merged branch with
   `git branch -d`, then `git worktree prune`.
6. Logs every step to `<main checkout>/.claude/logs/worktree-cleanup.log`.

Safety rules:

- Never `rm -rf`. `git worktree remove` without `--force` refuses a worktree with modified
  tracked files; the hook reports it as `SKIPPED` and leaves it for you.
- The artifact copy runs before the removal, so git-ignored reports are not lost.
- It needs `jq` to read the hook input; without `jq` it does nothing.

Install:

```bash
mkdir -p ~/.claude/hooks
cp scripts/hooks/cleanup-worktrees.sh ~/.claude/hooks/
chmod +x ~/.claude/hooks/cleanup-worktrees.sh
```

Then register it in `~/.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [{"type": "command", "command": "~/.claude/hooks/cleanup-worktrees.sh"}]
      }
    ]
  }
}
```

Remove: delete that entry from `~/.claude/settings.json` and the file from
`~/.claude/hooks/`. Cleanup then falls back to the manual procedure.

Test: `python3 -m unittest discover -s scripts/tests -p test_cleanup_hook.py`.
