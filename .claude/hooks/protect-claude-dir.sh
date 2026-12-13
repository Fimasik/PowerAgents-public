#!/bin/bash
# PreToolUse hook - Warn before editing .claude/ directory files
# This provides an extra layer of awareness when modifying automation config

INPUT=$(cat)
FILE_PATH=$(echo "$INPUT" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("file_path",""))' 2>/dev/null)

# Check if the file path is within .claude/ directory
if [[ "$FILE_PATH" == *".claude/"* ]]; then
    # Get the relative path for cleaner output
    RELATIVE_PATH="${FILE_PATH##*.claude/}"

    echo "WARNING: About to modify automation config file:"
    echo "  .claude/$RELATIVE_PATH"
    echo ""
    echo "This file affects Claude Code behavior. Changes are immediate."
    echo ""
    echo "Type of file:"

    if [[ "$RELATIVE_PATH" == agents/* ]]; then
        echo "  - Agent prompt (affects agent behavior)"
    elif [[ "$RELATIVE_PATH" == commands/* ]]; then
        echo "  - Slash command (affects /command workflows)"
    elif [[ "$RELATIVE_PATH" == skills/* ]]; then
        echo "  - Skill (affects auto-loaded knowledge)"
    elif [[ "$RELATIVE_PATH" == hooks/* ]]; then
        echo "  - Hook script (affects automation triggers)"
    elif [[ "$RELATIVE_PATH" == "settings.local.json" ]]; then
        echo "  - Settings (affects permissions and hooks config)"
    else
        echo "  - Configuration file"
    fi
fi
