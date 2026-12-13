#!/bin/bash
#
# Runs the unittest suites of the scripts layer and the skill budget check.
#
#   bash scripts/run_tests.sh               # scripts/tests, tools/pa/tests, budget
#   bash scripts/run_tests.sh --dir <path>  # only that directory

REPO_ROOT=$(cd "$(dirname "$0")/.." && pwd)

BUDGET=false

if [ "$#" -eq 0 ]; then
    BUDGET=true
    DIRS=("$REPO_ROOT/scripts/tests" "$REPO_ROOT/tools/pa/tests")
elif [ "$#" -eq 2 ] && [ "$1" = "--dir" ]; then
    DIRS=("$2")
else
    echo "usage: run_tests.sh [--dir <path>]" >&2
    exit 2
fi

FOUND=false
STATUS=0

for dir in "${DIRS[@]}"; do
    [ -d "$dir" ] || continue
    FOUND=true
    python3 -m unittest discover -s "$dir" -p 'test_*.py'
    rc=$?
    # Python >= 3.12 exits 5 when a suite holds no tests.
    if [ "$rc" -eq 5 ]; then
        echo "no tests found in $dir"
    elif [ "$rc" -ne 0 ]; then
        STATUS=1
    fi
done

if [ "$FOUND" = false ]; then
    echo "no tests found"
fi

# Skill descriptions are part of every session's prefix; hold them to a budget.
if [ "$BUDGET" = true ] && [ -f "$REPO_ROOT/scripts/skill_budget.py" ]; then
    if ! report=$(python3 "$REPO_ROOT/scripts/skill_budget.py"); then
        echo "$report" | grep '^FAIL'
        STATUS=1
    fi
fi

exit $STATUS
