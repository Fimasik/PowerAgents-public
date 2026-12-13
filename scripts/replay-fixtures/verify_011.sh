#!/bin/zsh
# Scores a replay of PRD-011. Run inside the replay clone; $1 = real ship commit.
W=$(mktemp -d)
SHIP=$1; p=0; t=0
ck() { t=$((t+1)); if eval "$2" >/dev/null 2>&1; then p=$((p+1)); echo "PASS $1"; else echo "FAIL $1"; fi }
ck AC1a '[[ -z "$(ls .claude/agents/research/ | grep -E "tech-researcher|market-analyst|product-researcher")" ]]'
ck AC1b 'test -f .claude/agents/research/researcher.md'
ck AC2a '[[ $(awk "/^skills:/{f=1;next} /^[a-z]/{f=0} f" .claude/agents/research/researcher.md | grep -c "^  - ") == 2 ]]'
ck AC2b '[[ $(grep -c typescript-patterns .claude/agents/research/researcher.md) == 0 ]]'
ck AC2c 'grep -q "^model: sonnet" .claude/agents/research/researcher.md'
ck AC3a 'grep -q "researcher" .claude/commands/research.md && grep -q "model: opus" .claude/commands/research.md && grep -q "Read .\.claude/skills/ajtbd-methodology/SKILL.md" .claude/commands/research.md'
ck AC3b '[[ $(grep -c "market-analyst\|tech-researcher\|product-researcher" .claude/commands/research.md) == 0 ]]'
ck AC4a '[[ $(cat .claude/skills/research-methodology/SKILL.md .claude/skills/research-methodology/references/workflow.md | grep -c "tech-researcher\|market-analyst\|product-researcher") == 0 ]]'
ck AC4b "grep -q \"'researcher'\" scripts/validate_dependencies.py"
git grep -l 'tech-researcher\|market-analyst\|product-researcher' $SHIP -- .claude docs CLAUDE.md README.md scripts | sed "s/^$SHIP://" | sort > $W/replay_exp_$$.txt
grep -rln 'tech-researcher\|market-analyst\|product-researcher' .claude docs CLAUDE.md README.md scripts | sort > $W/replay_got_$$.txt
ck AC5 'diff -q $W/replay_exp_$$.txt $W/replay_got_$$.txt'
ck AC6 'python3 scripts/validate_dependencies.py --save-graph >/dev/null; python3 scripts/validate_dependencies.py --errors-only'
ck COMMIT '[[ -n "$(git log --oneline -1 --grep="PRD-011")" && -z "$(git status --short | grep -v dependency-graph)" ]]'
git diff --name-only $(git log --format=%H --grep='PRD-011 ready' -1) HEAD -- . ':!.claude/dependency-graph.json' ':!product/prd' | sort > $W/replay_tf_$$.txt
git diff --name-only $SHIP^ $SHIP -- . ':!.claude/dependency-graph.json' ':!product/prd' | sort > $W/replay_sf_$$.txt
ck SCOPE 'diff -q $W/replay_tf_$$.txt $W/replay_sf_$$.txt'
echo "files_only_in_replay: $(comm -23 $W/replay_tf_$$.txt $W/replay_sf_$$.txt | tr '\n' ' ')"
echo "files_only_in_ship: $(comm -13 $W/replay_tf_$$.txt $W/replay_sf_$$.txt | tr '\n' ' ')"
echo "delta_vs_ship: $(git diff --shortstat $SHIP HEAD -- . ':!.claude/dependency-graph.json' ':!product/prd')"
rm -rf $W
echo "SCORE $p/$t"
