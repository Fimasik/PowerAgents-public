#!/bin/bash
#
# Runs the unittest suites of the scripts layer and the skill budget check.
#
#   bash scripts/run_tests.sh               # scripts/tests, tools/pa/tests, budget
#   bash scripts/run_tests.sh --dir <path>  # only that directory
#
# Every test class runs in its own process, PA_TEST_JOBS at a time (default: half the
# CPUs, at least 2). A unit's output is shown only when it fails; each unit prints
# one line with its time, so a slow one is visible.
# A class inherited by several modules runs once per module, as `discover` runs it.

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

JOBS=${PA_TEST_JOBS:-}
if ! [[ "$JOBS" =~ ^[1-9][0-9]*$ ]]; then
    CPUS=$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 2)
    JOBS=$(( CPUS / 2 ))
    [ "$JOBS" -ge 2 ] || JOBS=2
fi

OUT=$(mktemp -d "${TMPDIR:-/tmp}/run_tests.XXXXXX")
trap 'rm -rf "$OUT"' EXIT

# One unit (a module or module.Class): run it in its directory (as `discover -s <dir>` would), keep its output,
# record its exit code. Python >= 3.12 exits 5 when a unit holds no tests.
run_module() {
    dir=$1; name=$2; out=$3
    key=$(printf '%s' "$dir/$name" | tr '/ ' '__')
    start=$(date +%s)
    (cd "$dir" && python3 -m unittest "$name") >"$out/$key.log" 2>&1
    rc=$?
    echo "$rc" >"$out/$key.rc"
    printf '%s %ss %s\n' "$([ "$rc" -eq 0 ] || [ "$rc" -eq 5 ] && echo ok || echo FAIL)" \
        "$(( $(date +%s) - start ))" "$dir/$name"
}
export -f run_module

# The units to run: every test class (module.Class), biggest module first, so one long
# module does not hold the whole run. A module that does not import is one unit, so its
# error is shown.
UNITS_PY='
import os, sys, unittest
loader = unittest.TestLoader()
files = sorted((f for f in os.listdir(".") if f.startswith("test_") and f.endswith(".py")),
               key=lambda f: -os.path.getsize(f))
for f in files:
    mod = f[:-3]
    try:
        suite = loader.loadTestsFromName(mod)
    except Exception:
        print(mod); continue
    def flat(s):
        for t in s:
            if isinstance(t, unittest.TestSuite): yield from flat(t)
            else: yield t
    classes = []
    for t in flat(suite):
        name = "%s.%s" % (mod, type(t).__name__)
        if "_FailedTest" in type(t).__name__ or not hasattr(sys.modules.get(mod), type(t).__name__):
            name = mod
        if name not in classes: classes.append(name)
    for c in (classes if mod not in classes else [mod]):
        print(c)
'

FOUND=false
STATUS=0

for dir in "${DIRS[@]}"; do
    [ -d "$dir" ] || continue
    FOUND=true
    (cd "$dir" && python3 -c "$UNITS_PY") | while IFS= read -r unit; do
        printf '%s\0%s\0%s\0' "$dir" "$unit" "$OUT"
    done
done | xargs -0 -n 3 -P "$JOBS" bash -c 'run_module "$@"' _

for rc_file in "$OUT"/*.rc; do
    [ -e "$rc_file" ] || continue
    rc=$(cat "$rc_file")
    if [ "$rc" -ne 0 ] && [ "$rc" -ne 5 ]; then
        STATUS=1
        echo "---- ${rc_file%.rc}.log"
        cat "${rc_file%.rc}.log"
    fi
done

for dir in "${DIRS[@]}"; do
    [ -d "$dir" ] && FOUND=true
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

[ "$STATUS" -eq 0 ] && echo "OK" || echo "FAILED"
exit $STATUS
