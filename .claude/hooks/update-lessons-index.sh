#!/bin/bash
# PostToolUse hook - Auto-update lessons INDEX.md when lessons are modified
# Registered for every Edit|Write (the matcher only filters by tool name), so this
# script reads the hook's stdin JSON itself and exits unless tool_input.file_path
# resolves under product/lessons/ - only then does it recount and rewrite INDEX.md.

PROJECT_DIR="${CLAUDE_PROJECT_DIR:-$(pwd)}"
LESSONS_DIR="$PROJECT_DIR/product/lessons"
INDEX_FILE="$LESSONS_DIR/INDEX.md"

# Hook stdin is always a pipe; a TTY means a manual invocation with no payload — do not block on cat.
if [ -t 0 ]; then
    exit 0
fi

INPUT=$(cat)
FILE_PATH=$(echo "$INPUT" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("file_path",""))' 2>/dev/null)

if [ -z "$FILE_PATH" ]; then
    exit 0
fi

IS_LESSON_FILE=$(python3 -c '
import os, sys
file_path, project_dir = sys.argv[1], sys.argv[2]
lessons_dir = os.path.realpath(os.path.join(project_dir, "product/lessons"))
target = file_path if os.path.isabs(file_path) else os.path.join(project_dir, file_path)
target = os.path.realpath(target)
print("1" if target == lessons_dir or target.startswith(lessons_dir + os.sep) else "0")
' "$FILE_PATH" "$PROJECT_DIR" 2>/dev/null)

if [ "$IS_LESSON_FILE" != "1" ]; then
    exit 0
fi

# Only run if lessons directory exists
if [ ! -d "$LESSONS_DIR" ]; then
    exit 0
fi

# Count files
PATTERNS_COUNT=$(find "$LESSONS_DIR/patterns" -name "*.md" 2>/dev/null | wc -l | tr -d ' ')
RULES_COUNT=$(find "$LESSONS_DIR/rules" -name "*.md" 2>/dev/null | wc -l | tr -d ' ')
POSTMORTEMS_COUNT=$(find "$LESSONS_DIR/post-mortems" -name "*.md" 2>/dev/null | wc -l | tr -d ' ')

# Update stats in INDEX.md if it exists
if [ -f "$INDEX_FILE" ]; then
    # Update the stats section and last-updated date in one portable pass
    # (no in-place flag — its syntax differs between BSD and GNU sed; temp file + cat-back works on
    # both and keeps INDEX.md's inode/mode, unlike mv from a 0600 mktemp file)
    TODAY=$(date '+%Y-%m-%d')
    TMP_FILE=$(mktemp)
    sed \
      -e "s/| Success Patterns | [0-9]* |/| Success Patterns | $PATTERNS_COUNT |/" \
      -e "s/| Prevention Rules | [0-9]* .*/| Prevention Rules | $RULES_COUNT |/" \
      -e "s/| Post-Mortems | [0-9]* |/| Post-Mortems | $POSTMORTEMS_COUNT |/" \
      -e "s/\*\*Last updated\*\*: [0-9-]*/\*\*Last updated\*\*: $TODAY/" \
      "$INDEX_FILE" > "$TMP_FILE" && cat "$TMP_FILE" > "$INDEX_FILE"
    rm -f "$TMP_FILE"

    echo "Lessons INDEX.md updated: $PATTERNS_COUNT patterns, $RULES_COUNT rules, $POSTMORTEMS_COUNT post-mortems"
fi
