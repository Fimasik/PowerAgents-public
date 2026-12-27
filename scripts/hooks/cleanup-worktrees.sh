#!/bin/sh
# PreToolUse hook: clean up merged worktrees before a PRODUCTION `git push`.
#
# Trigger policy (repo-aware, 2026-06-11):
#   Repos WITH a `production` branch (staging on the target, production by promote):
#   - `git push` / `git push origin main` → STAGING deploy → cleanup SKIPPED
#     (worktrees stay alive for ongoing iteration against staging).
#   - `git push origin main:production` (and other `*:production` refspecs)
#     → PRODUCTION deploy → cleanup RUNS.
#   Repos WITHOUT any `production` branch (e.g. PowerAgents):
#   - every push is final → cleanup RUNS on plain `git push` too.
#   - Override: set `CLEANUP_WORKTREES_FORCE=1` to force cleanup on any push.
#
# Safety guarantees:
#   - NEVER `rm -rf` — uses `git worktree remove`, which blocks on modified
#     *tracked* files (manual --force required if user really wants it gone).
#   - Before removing, copies untracked artifacts in known-gitignored dirs
#     (product/runbooks, product/review, product/sessions, product/plans,
#     product/think, product/UAT, product/ai_tasks) into the main repo with
#     `cp -rn` (no clobber — never overwrites main-repo files). This prevents
#     the silent data loss caused by the prior version of this hook.
#   - Auto-detects target branch (main → master → develop) instead of hardcoding.
#   - Matches auto-managed branch patterns: worktree-*, ship/*, session/*,
#     prd/*, wave/*, AI/prd-* (merged ones only). With tools/pa/cleanup.py every one
#     of them is taken only when `cleanup.py hook-take` exits 0 - not owned by a pending
#     wave-controller cleanup, a commit made on the branch, no process working in the
#     worktree - before anything is copied out of it; the exit code decides, never the
#     output. Without it, PRD session branches are kept and the others are taken.
#   - With tools/pa/cleanup.py the artifact copy follows `cleanup.keep_dirs`; a file
#     that differs from main's is saved next to it under the branch tag
#     (`same.PRD-030.md`, `same.ship-y.md`). Manual branches are NEVER touched.

INPUT=$(cat)
COMMAND=$(echo "$INPUT" | jq -r '.tool_input.command // ""' 2>/dev/null)

# Only run on git push commands. Also match `git push` inside compound
# commands (`cmd1 && git push`, `cmd1; git push`, `git push | tail`) —
# the prefix-only match silently skipped those.
case "$COMMAND" in
  git\ push*|*"; git push"*|*"& git push"*|*"| git push"*) ;;
  *) exit 0 ;;
esac

# Production-push detection: cleanup runs ONLY when pushing to the
# `production` branch (or when explicitly forced). Staging deploys go via
# push-to-main and must preserve worktrees so the user can continue
# iterating against staging without losing in-flight branches and
# gitignored artifacts (product/review, product/runbooks, etc).
#
# Patterns matched as production push (word-boundary-safe):
#   - `git push origin main:production`            (current promote command)
#   - `git push origin hotfix/<name>:production`   (hotfix promote)
#   - `git push origin production`                 (bare push to production)
#   - `git push origin HEAD:production`            (refspec form)
#   - Any of the above with trailing flags (`--force`, etc).
# `:production-staging` or `production-foo` are NOT matched (word-boundary
# requires `production` at end of token or followed by space).
PROD_PUSH=0
case "$COMMAND" in
  *":production")    PROD_PUSH=1 ;;
  *":production "*)  PROD_PUSH=1 ;;
  *" production")    PROD_PUSH=1 ;;
  *" production "*)  PROD_PUSH=1 ;;
esac

# Repo-aware: the staging/production split only applies to repos that HAVE a
# `production` branch (local or remote-tracking). A repo without one deploys
# straight from its target branch — every push is final, cleanup must run.
HAS_PROD_BRANCH=0
if git show-ref --verify --quiet refs/heads/production 2>/dev/null || \
   git for-each-ref --format='x' 'refs/remotes/*/production' 2>/dev/null | grep -q x; then
  HAS_PROD_BRANCH=1
fi

# Resolve main repo path early so we can log the skip/run decision in the
# repo's own log file (consistent with cleanup logs below).
MAIN_REPO_PROBE=$(git worktree list --porcelain 2>/dev/null | head -1 | sed 's/worktree //')
if [ -n "$MAIN_REPO_PROBE" ] && [ -d "$MAIN_REPO_PROBE" ]; then
  SKIP_LOG_DIR="$MAIN_REPO_PROBE/.claude/logs"
  mkdir -p "$SKIP_LOG_DIR" 2>/dev/null
  SKIP_LOG="$SKIP_LOG_DIR/worktree-cleanup.log"
else
  SKIP_LOG="/dev/null"
fi

if [ "$PROD_PUSH" = "0" ] && [ "$HAS_PROD_BRANCH" = "1" ] && [ "$CLEANUP_WORKTREES_FORCE" != "1" ]; then
  echo "$(date): non-production push in staging/production repo — cleanup SKIPPED (cmd: $COMMAND)" >> "$SKIP_LOG"
  exit 0
fi

if [ "$PROD_PUSH" = "1" ]; then
  echo "$(date): production push detected — cleanup RUNNING (cmd: $COMMAND)" >> "$SKIP_LOG"
elif [ "$HAS_PROD_BRANCH" = "0" ]; then
  echo "$(date): no production branch in repo — push is final, cleanup RUNNING (cmd: $COMMAND)" >> "$SKIP_LOG"
else
  echo "$(date): CLEANUP_WORKTREES_FORCE=1 — cleanup RUNNING despite non-production push (cmd: $COMMAND)" >> "$SKIP_LOG"
fi

# Resolve main repo path (first entry in `git worktree list` is always main)
MAIN_REPO=$(git worktree list --porcelain 2>/dev/null | head -1 | sed 's/worktree //')
if [ -z "$MAIN_REPO" ] || [ ! -d "$MAIN_REPO" ]; then
  exit 0
fi

PA_CLEANUP="$MAIN_REPO/tools/pa/cleanup.py"  # the wave controller's cleanup rules
# An older tools/pa (projects get a copy) may not know `keep --branch`: then artifacts are
# copied without the tag save, and the log says so.
KEEP_BRANCH=0
if [ -f "$PA_CLEANUP" ] && python3 "$PA_CLEANUP" keep --help 2>/dev/null | grep -q -- '--branch'; then
  KEEP_BRANCH=1
fi

LOG_DIR="$MAIN_REPO/.claude/logs"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/worktree-cleanup.log"
echo "$(date): cleanup triggered by: $COMMAND" >> "$LOG"

# Detect target branch dynamically
TARGET=""
for candidate in main master develop; do
  if git -C "$MAIN_REPO" show-ref --verify --quiet "refs/heads/$candidate" 2>/dev/null; then
    TARGET="$candidate"
    break
  fi
done
if [ -z "$TARGET" ]; then
  echo "  no target branch found (main/master/develop) — skipping" >> "$LOG"
  exit 0
fi
echo "  target branch: $TARGET" >> "$LOG"

# Build worktree | branch list
WT_LIST=$(git -C "$MAIN_REPO" worktree list --porcelain | awk '
  /^worktree /{wt=$2}
  /^branch refs\/heads\//{
    br=$2; sub("refs/heads/","",br);
    print wt "|" br
  }
')

REMOVED=0
KEPT=0
HELD=0
COPIED_DIRS=0
SKIPPED_UNSAFE=0

# Heredoc keeps the loop in current shell so counters persist across iterations
while IFS='|' read -r wt br; do
  # Skip empty lines and the main repo itself
  if [ -z "$wt" ] || [ "$wt" = "$MAIN_REPO" ]; then
    continue
  fi

  # Only auto-clean known patterns
  case "$br" in
    worktree-*|ship/*|session/*|prd/*|wave/*|AI/prd-*) ;;
    *)
      echo "  skip (manual branch pattern): $wt [$br]" >> "$LOG"
      continue
      ;;
  esac

  # Worktree dir missing — `git worktree prune` (later) handles the admin entry
  if [ ! -d "$wt" ]; then
    echo "  prunable (no dir): $wt [$br]" >> "$LOG"
    continue
  fi

  # Branch must be merged into target
  if ! git -C "$MAIN_REPO" merge-base --is-ancestor "$br" "$TARGET" 2>/dev/null; then
    KEPT=$((KEPT + 1))
    echo "  kept (not merged into $TARGET): $wt [$br]" >> "$LOG"
    continue
  fi

  # Every pattern is taken only by `cleanup.py hook-take`, before anything is copied
  # out: not while the wave journal has it launched and not cleaned (the controller owns
  # it), not before a commit was made on the branch (a fresh one is an ancestor too), not
  # while a process has its working directory in it. The exit code decides: a failure
  # without output holds it too. No cleanup.py in the repo: PRD branches are held, the
  # older patterns keep the plain path below.
  WHY=""
  if [ -f "$PA_CLEANUP" ]; then
    WHY=$(python3 "$PA_CLEANUP" hook-take --main "$MAIN_REPO" --branch "$br" --worktree "$wt" 2>&1)
    RC=$?
    if [ "$RC" -eq 0 ]; then
      WHY=""
    elif [ -z "$WHY" ]; then
      WHY="hook-take failed (exit $RC)"
    fi
  else
    case "$br" in
      prd/*|wave/*|AI/prd-*) WHY="no tools/pa/cleanup.py" ;;
    esac
  fi
  if [ -n "$WHY" ]; then
    HELD=$((HELD + 1))
    echo "  held ($WHY): $wt [$br]" >> "$LOG"
    continue
  fi

  # A worktree with modified tracked files stays (`git worktree remove` would refuse):
  # nothing is moved out of it.
  DIRTY=$(git -C "$wt" status --porcelain --untracked-files=no 2>&1 | head -3 | tr '\n' ' ')
  if [ -n "$DIRTY" ]; then
    SKIPPED_UNSAFE=$((SKIPPED_UNSAFE + 1))
    echo "  SKIPPED (modified tracked files: $DIRTY): $wt [$br]" >> "$LOG"
    continue
  fi

  # SAFETY: copy untracked artifacts to the main repo before removing the worktree,
  # never overwriting. With tools/pa/cleanup.py: its `cleanup.keep_dirs` (what the wave
  # controller saves; verified copies leave the worktree so they do not block the
  # removal); a failure keeps the worktree. Without it: the known dirs with `cp -rn`.
  if [ -f "$PA_CLEANUP" ]; then
    if [ "$KEEP_BRANCH" = "1" ]; then
      OUT=$(python3 "$PA_CLEANUP" keep --worktree "$wt" --main "$MAIN_REPO" --branch "$br" 2>&1)
      KRC=$?
    else
      echo "    tools/pa/cleanup.py keep has no --branch (an older copy): no tag save" >> "$LOG"
      OUT=$(python3 "$PA_CLEANUP" keep --worktree "$wt" --main "$MAIN_REPO" 2>&1)
      KRC=$?
    fi
    if [ "$KRC" -eq 0 ] && echo "$OUT" | grep -q "kept in the worktree"; then
      # `keep` left a file it did not save (an older copy with no tag save): removing
      # the worktree would lose it
      SKIPPED_UNSAFE=$((SKIPPED_UNSAFE + 1))
      echo "  SKIPPED (keep left files in the worktree: $OUT): $wt [$br]" >> "$LOG"
      continue
    elif [ "$KRC" -eq 0 ]; then
      if [ -n "$OUT" ]; then
        COPIED_DIRS=$((COPIED_DIRS + 1))
        echo "    $OUT (from $wt)" >> "$LOG"
      fi
    else
      SKIPPED_UNSAFE=$((SKIPPED_UNSAFE + 1))
      echo "  SKIPPED (artifacts not copied: $OUT): $wt [$br]" >> "$LOG"
      continue
    fi
  fi
  [ -f "$PA_CLEANUP" ] || for artifact_dir in product/runbooks product/review product/sessions product/plans product/think product/UAT product/ai_tasks; do
    if [ -d "$wt/$artifact_dir" ] && [ -n "$(find "$wt/$artifact_dir" -type f 2>/dev/null | head -1)" ]; then
      mkdir -p "$MAIN_REPO/$artifact_dir"
      if cp -rn "$wt/$artifact_dir/." "$MAIN_REPO/$artifact_dir/" 2>>"$LOG"; then
        COPIED_DIRS=$((COPIED_DIRS + 1))
        echo "    copied artifacts: $artifact_dir (from $wt)" >> "$LOG"
      fi
    fi
  done

  # Remove worktree via git (NOT rm -rf). Blocks on modified tracked files.
  if RMOUT=$(git -C "$MAIN_REPO" worktree remove "$wt" 2>&1); then
    REMOVED=$((REMOVED + 1))
    echo "  removed: $wt [$br]" >> "$LOG"
  else
    SKIPPED_UNSAFE=$((SKIPPED_UNSAFE + 1))
    echo "  SKIPPED (git worktree remove: $(echo "$RMOUT" | tail -1)): $wt [$br]" >> "$LOG"
  fi
done <<EOF
$WT_LIST
EOF

# Prune stale admin entries (worktrees deleted manually outside git)
git -C "$MAIN_REPO" worktree prune 2>/dev/null

# Delete merged auto-managed branches
DELETED_BRANCHES=0
MERGED_BRANCHES=$(git -C "$MAIN_REPO" branch --merged "$TARGET" 2>/dev/null | sed 's/^[* ]*//' | grep -E '^(worktree-|ship/|session/|prd/|wave/|AI/prd-)' || true)
if [ -n "$MERGED_BRANCHES" ]; then
  for b in $MERGED_BRANCHES; do
    if [ -f "$PA_CLEANUP" ]; then
      if ! python3 "$PA_CLEANUP" hook-take --main "$MAIN_REPO" --branch "$b" >/dev/null 2>&1; then
        echo "  kept branch: $b" >> "$LOG"
        continue
      fi
    else
      case "$b" in
        prd/*|wave/*|AI/prd-*)
          echo "  kept branch: $b" >> "$LOG"
          continue
          ;;
      esac
    fi
    if git -C "$MAIN_REPO" branch -d "$b" 2>>"$LOG"; then
      DELETED_BRANCHES=$((DELETED_BRANCHES + 1))
      echo "  deleted branch: $b" >> "$LOG"
    fi
  done
fi

echo "$(date): done — removed=$REMOVED kept=$KEPT held=$HELD copied_dirs=$COPIED_DIRS skipped_unsafe=$SKIPPED_UNSAFE branches_deleted=$DELETED_BRANCHES" >> "$LOG"

# Surface result to Claude only when something happened
if [ "$REMOVED" -gt 0 ] || [ "$COPIED_DIRS" -gt 0 ] || [ "$SKIPPED_UNSAFE" -gt 0 ] || [ "$DELETED_BRANCHES" -gt 0 ]; then
  MSG="Worktree pre-push cleanup: removed=$REMOVED kept_unmerged=$KEPT held_by_gate=$HELD branches_deleted=$DELETED_BRANCHES"
  if [ "$COPIED_DIRS" -gt 0 ]; then
    MSG="$MSG, copied_artifact_dirs=$COPIED_DIRS (saved before removal)"
  fi
  if [ "$SKIPPED_UNSAFE" -gt 0 ]; then
    MSG="$MSG, SKIPPED $SKIPPED_UNSAFE worktree(s) — reasons in .claude/logs/worktree-cleanup.log, investigate before forcing"
  fi
  printf '{"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": "%s"}}\n' "$MSG"
fi

exit 0
