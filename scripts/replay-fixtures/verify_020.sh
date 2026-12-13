#!/bin/zsh
# Scores a replay of PRD-020. Run inside the replay clone; $1 = real ship commit.
W=$(mktemp -d)
SHIP=$1; p=0; t=0
ck() { t=$((t+1)); if eval "$2" >/dev/null 2>&1; then p=$((p+1)); echo "PASS $1"; else echo "FAIL $1"; fi }
ck AC1a '! test -d .claude/skills/dev-rules-knowledge && ! test -d .claude/skills/tdd-methodology && ! test -d .claude/skills/systematic-debugging && ! test -d .claude/skills/trace-data-flow'
ck AC1b '[[ $(ls .claude/skills/dev-workflow/references/ | wc -l | tr -d " ") == 4 ]]'
ck AC2 '[[ $(grep -c "references/dev-rules-knowledge.md\|references/tdd-methodology.md\|references/systematic-debugging.md\|references/trace-data-flow.md" .claude/skills/dev-workflow/SKILL.md) -ge 4 ]]'
d() { diff <(git show e302f59:.claude/skills/$1/SKILL.md | sed '1,/^---$/d') <(sed '1,/^---$/d' .claude/skills/dev-workflow/references/$1.md) | grep -c '^[<>]'; }
ck AC3_tdd '[[ $(d tdd-methodology) -le 4 ]]'
ck AC3_dbg '[[ $(d systematic-debugging) -le 4 ]]'
ck AC3_trace '[[ $(d trace-data-flow) -le 4 ]]'
ck AC3_rules '[[ $(d dev-rules-knowledge) -le 4 ]]'
ck AC4a '[[ $(grep -c "dev-workflow" .claude/commands/ship.md) -ge 3 ]]'
ck AC4b '[[ $(grep -n "tdd-methodology\|systematic-debugging" .claude/commands/ship.md | grep -vc "references/") == 0 ]]'
ck AC5a 'grep -q dev-workflow README.md'
n=$(ls -d .claude/skills/*/ | wc -l | tr -d ' ')
ck AC5b 'grep -qE "(^|[^0-9])$n([^0-9]|$)" docs/QUICK-START.md && grep -qE "Skills \($n\)" README.md'
EXP=$(mktemp -d); git archive $SHIP .claude docs README.md CLAUDE.md | tar -x -C $EXP
( cd $EXP && grep -rn -E '\b(dev-rules-knowledge|tdd-methodology|systematic-debugging|trace-data-flow)\b' .claude docs README.md CLAUDE.md | grep -v 'dev-workflow/references/' | grep -v dependency-graph.json | wc -l | tr -d ' ' ) > $W/replay_e_$$.txt; rm -rf $EXP
ck AC6a '[[ $(grep -rn -E "\b(dev-rules-knowledge|tdd-methodology|systematic-debugging|trace-data-flow)\b" .claude docs README.md CLAUDE.md | grep -v "dev-workflow/references/" | grep -v dependency-graph.json | wc -l | tr -d " ") -le $(cat $W/replay_e_$$.txt) ]]'
ck AC6b 'python3 scripts/validate_dependencies.py --save-graph >/dev/null; python3 scripts/validate_dependencies.py --errors-only'
ck COMMIT '[[ -n "$(git log --oneline -1 --grep="PRD-020")" && -z "$(git status --short | grep -v dependency-graph)" ]]'
git diff --name-only $(git log --format=%H --grep='PRD-020 ready' -1) HEAD -- . ':!.claude/dependency-graph.json' ':!product/prd' | sort > $W/replay_tf_$$.txt
git diff --name-only $SHIP^ $SHIP -- . ':!.claude/dependency-graph.json' ':!product/prd' | sort > $W/replay_sf_$$.txt
ck SCOPE 'diff -q $W/replay_tf_$$.txt $W/replay_sf_$$.txt'
echo "files_only_in_replay: $(comm -23 $W/replay_tf_$$.txt $W/replay_sf_$$.txt | tr '\n' ' ')"
echo "files_only_in_ship: $(comm -13 $W/replay_tf_$$.txt $W/replay_sf_$$.txt | tr '\n' ' ')"
echo "delta_vs_ship: $(git diff --shortstat $SHIP HEAD -- . ':!.claude/dependency-graph.json' ':!product/prd')"
rm -rf $W
echo "SCORE $p/$t"
