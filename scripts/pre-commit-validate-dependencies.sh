#!/bin/bash
#
# Pre-commit hook for dependency validation
#
# Installation:
#   ln -sf ../../scripts/pre-commit-validate-dependencies.sh .git/hooks/pre-commit
#
# Or add to your .git/hooks/pre-commit:
#   ./scripts/pre-commit-validate-dependencies.sh
#
# What it does:
#   1. Checks if any PowerAgents artifacts were modified
#   2. Runs dependency validation on changed files
#   3. Fails if broken references are found
#   4. Shows blast radius warnings for high-impact changes
#

set -e

# Colors for output
RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
NC='\033[0m' # No Color

# Find the repository root
REPO_ROOT=$(git rev-parse --show-toplevel)
cd "$REPO_ROOT"

# Check if any PowerAgents artifacts are staged
STAGED_FILES=$(git diff --cached --name-only)
ARTIFACTS_CHANGED=false

# Run the tests when scripts are staged. This hook is one file shared by every
# worktree, so skip worktrees that do not have the runner yet.
for file in $STAGED_FILES; do
    if [[ "$file" == scripts/*.py ]] || [[ "$file" == tools/pa/* ]]; then
        if [ -f scripts/run_tests.sh ]; then
            echo -e "${YELLOW}Scripts changed - running tests...${NC}"
            # Drop git's hook variables (GIT_DIR, GIT_INDEX_FILE, ...) so that
            # tests creating temporary repos cannot touch this one.
            if ! (unset $(git rev-parse --local-env-vars); bash scripts/run_tests.sh); then
                echo -e "${RED}❌ Tests failed!${NC}"
                echo "Run: bash scripts/run_tests.sh"
                exit 1
            fi
        fi
        break
    fi
done

# PRD format and freeze. A shipped PRD is frozen; queued PRDs must lint clean
# (prd.py skips ids below 025, the legacy format). Only worktrees that have the
# script run this step.
PRD_STAGED=false
for file in $STAGED_FILES; do
    if [[ "$file" == product/prd/[0-9]*.md ]]; then
        PRD_STAGED=true
        break
    fi
done
if [ "$PRD_STAGED" = true ] && [ -f tools/pa/prd.py ]; then
    if ! python3 tools/pa/prd.py freeze-check --staged; then
        echo -e "${RED}❌ Shipped PRD changed - open a new PRD with fixes: [N]${NC}"
        exit 1
    fi
    PRD_LINT_FILES=$(git diff --cached --name-only --diff-filter=d -- 'product/prd/[0-9]*.md')
    if [ -n "$PRD_LINT_FILES" ]; then
        # shellcheck disable=SC2086
        if ! python3 tools/pa/prd.py lint $PRD_LINT_FILES; then
            echo -e "${RED}❌ PRD format problems${NC}"
            echo "Run: python3 tools/pa/prd.py lint <file>"
            exit 1
        fi
    fi
fi

for file in $STAGED_FILES; do
    if [[ "$file" == .claude/commands/* ]] || \
       [[ "$file" == .claude/skills/* ]] || \
       [[ "$file" == .claude/agents/* ]] || \
       [[ "$file" == .poweragents/config.json ]] || \
       [[ "$file" == tools/pa/config.example.json ]] || \
       [[ "$file" == tools/pa/routing.json ]]; then
        ARTIFACTS_CHANGED=true
        break
    fi
done

# Exit early if no artifacts changed
if [ "$ARTIFACTS_CHANGED" = false ]; then
    exit 0
fi

echo -e "${YELLOW}PowerAgents artifacts changed - running dependency validation...${NC}"

# Run validation (errors only for speed)
VALIDATION_OUTPUT=$(python3 scripts/validate_dependencies.py --errors-only 2>&1) || true

# Check for errors
if echo "$VALIDATION_OUTPUT" | grep -q "Errors.*[1-9]"; then
    echo -e "${RED}❌ Dependency validation failed!${NC}"
    echo ""
    echo "$VALIDATION_OUTPUT" | head -50
    echo ""
    echo -e "${RED}Fix broken references before committing.${NC}"
    echo "Run: python3 scripts/validate_dependencies.py"
    exit 1
fi

# Regenerate the dependency graph and stage it.
#
# blast_radius.py reads .claude/dependency-graph.json — it does NOT build it.
# Without this step the cache only ever changed when someone ran --save-graph
# by hand, so it sat at its 2026-06-11 contents for six weeks while
# blast_radius.py --changed silently reported "no changed artifacts" for every
# commit. Regenerating here, before the blast radius runs, keeps the cache
# honest and puts it in the same commit as the change that invalidated it.
python3 scripts/validate_dependencies.py --save-graph --quiet >/dev/null 2>&1 || \
    echo -e "${YELLOW}⚠️  Could not regenerate .claude/dependency-graph.json${NC}"
git add .claude/dependency-graph.json 2>/dev/null || true

# Run blast radius check
BLAST_OUTPUT=$(python3 scripts/blast_radius.py --changed --pizdej 2>&1) || true

# Check for critical/high risk
if echo "$BLAST_OUTPUT" | grep -q "CRITICAL\|HIGH"; then
    echo -e "${YELLOW}⚠️  High blast radius detected:${NC}"
    echo ""
    echo "$BLAST_OUTPUT"
    echo ""
    echo -e "${YELLOW}Consider reviewing affected artifacts before pushing.${NC}"
    # Don't fail, just warn
fi

echo -e "${GREEN}✅ Dependency validation passed${NC}"
exit 0
