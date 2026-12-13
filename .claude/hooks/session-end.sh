#!/bin/bash
# SessionEnd hook - log session completion

PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$(pwd)}"
SESSION_ID="${CLAUDE_SESSION_ID:-$(date +%s)}"
SESSIONS_DIR="$PROJECT_DIR/product/sessions"

# Create sessions directory if it doesn't exist
mkdir -p "$SESSIONS_DIR"

# Find the most recent session journal for this session
JOURNAL=$(find "$SESSIONS_DIR" -name "*.md" -mmin -120 2>/dev/null | head -1)

if [ -n "$JOURNAL" ] && [ -f "$JOURNAL" ]; then
    # Update the journal with completion timestamp
    COMPLETED=$(date '+%Y-%m-%d %H:%M')

    # Check if session is still in progress
    if grep -q "Status: In Progress" "$JOURNAL" 2>/dev/null; then
        # Update status to completed
        sed -i '' "s/Status: In Progress/Status: Completed ($COMPLETED)/" "$JOURNAL" 2>/dev/null || true

        echo "Session journal updated: $(basename "$JOURNAL")"
    fi
fi

# Log session end
echo "Session ${SESSION_ID} ended at $(date '+%Y-%m-%d %H:%M')"
