#!/bin/bash
# SessionStart hook - inject context and recent lessons

# Get project directory
PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$(pwd)}"

echo "## Session Context"
echo ""
echo "**Session ID**: ${CLAUDE_SESSION_ID:-unknown}"
echo "**Project**: $(basename "$PROJECT_DIR")"
echo "**Time**: $(date '+%Y-%m-%d %H:%M')"
echo ""

# Show git status if in git repo
if [ -d "$PROJECT_DIR/.git" ]; then
    echo "### Git Status"
    echo "\`\`\`"
    cd "$PROJECT_DIR" && git branch --show-current 2>/dev/null || echo "detached HEAD"
    cd "$PROJECT_DIR" && git status --short 2>/dev/null | head -10
    echo "\`\`\`"
    echo ""
fi

# Show recent lessons if INDEX.md exists
if [ -f "$PROJECT_DIR/product/lessons/INDEX.md" ]; then
    echo "### Recent Lessons Available"
    echo ""
    head -30 "$PROJECT_DIR/product/lessons/INDEX.md" 2>/dev/null | grep -E "^\|.*\|$" | head -6
    echo ""
    echo "_Use \`/learn\` to access full lessons._"
    echo ""
fi

# Show active tasks if any exist
if [ -d "$PROJECT_DIR/product/prd" ]; then
    ACTIVE_TASKS=$(find "$PROJECT_DIR/product/prd" -name "*.md" -mtime -1 2>/dev/null | wc -l | tr -d ' ')
    if [ "$ACTIVE_TASKS" -gt 0 ]; then
        echo "### Recent Tasks ($ACTIVE_TASKS in last 24h)"
        echo ""
        find "$PROJECT_DIR/product/prd" -name "*.md" -mtime -1 2>/dev/null | head -5 | while read f; do
            echo "- $(basename "$f")"
        done
        echo ""
    fi
fi

# Check for in-progress session journals
if [ -d "$PROJECT_DIR/product/sessions" ]; then
    ACTIVE_SESSION=$(find "$PROJECT_DIR/product/sessions" -name "*.md" -mtime -1 2>/dev/null | while read f; do
        if grep -q "Status: In Progress" "$f" 2>/dev/null; then
            echo "$f"
        fi
    done | head -1)
    if [ -n "$ACTIVE_SESSION" ]; then
        echo "### Active Session Found"
        echo ""
        MODIFIED=$(stat -f "%Sm" -t "%Y-%m-%d %H:%M" "$ACTIVE_SESSION" 2>/dev/null) || MODIFIED=$(stat -c '%y' "$ACTIVE_SESSION" 2>/dev/null | cut -c1-16)
        echo "**Journal:** \`$(basename "$ACTIVE_SESSION")\` (last modified: $MODIFIED)"
        # Extract session goal
        GOAL=$(grep -A1 "## Session Goal" "$ACTIVE_SESSION" 2>/dev/null | tail -1 | head -c 200)
        if [ -n "$GOAL" ] && [ "$GOAL" != "" ]; then
            echo "**Goal:** $GOAL"
        fi
        # Extract last mode
        LAST_MODE=$(grep "^|" "$ACTIVE_SESSION" 2>/dev/null | grep -E "RESEARCH|PLANNING|IMPLEMENTATION" | tail -1 | head -c 100)
        if [ -n "$LAST_MODE" ]; then
            echo "**Last mode:** $LAST_MODE"
        fi
        echo ""
        echo "_Consider resuming: read journal and continue from last state_"
        echo ""
    fi
fi

# Show mode reminder
echo "### Mode Awareness"
echo ""
echo "- **RESEARCH mode**: Ask questions, search, compare. NO code."
echo "- **PLANNING mode**: Design approach. NO code yet."
echo "- **IMPLEMENTATION mode**: Write code after explicit confirmation."
