# Check safety gate: frozen, known limits

**Decision (2026-12-29, owner):** the gate in `tools/pa/prd.py` (`check_problems`) is frozen as of PRD-063 (`ddb3798`).

**Why:**
- The gate is a denylist parser over bash and zsh. Every review round of PRD-058, 062 and 063 found new crafted spellings, so hardening it never converges.
- The checks it gates are written by our own PRD sessions. It is there to catch mistakes, not an attacker, and it already refuses the ordinary dangerous forms.

**Rule:** findings about gate bypasses, from automatic security reviews or from evaluators, do not become PRDs. Add one line here instead.

**If real isolation is ever needed:** do it structurally, in one PRD. Run each check in a sandbox (macOS `sandbox-exec`) that allows writes only inside the repository and `$TMPDIR`. Do not patch the parser further.

## Known bypasses (not fixed)

- An in-place editor under `xargs`: `find … | xargs sed -i`, `xargs perl -i`. An option fed through `xargs`: `echo -delete | xargs find .`.
- `test`/`[`: an unquoted expansion can split into `-v NAME[...]`, the last word is not checked, and a brace list in a `-v` operand is not expanded.
- `printf $o …`, where `$o` splits into `-v name[...]`.
- A `for` loop that is nested, piped, in the background, after a keyword, or a function body without braces still makes its loop name trusted.
- Names the shell sets itself (`BASH_*`, zsh `MATCH`/`match`) can be trusted.
- zsh single-letter options are not checked: `-T`, `-4`.
- A command word held in a variable: `npm $v`, `python3 $o pip`.
- `mapfile -C` callbacks (bash 4 and later).
- `d=; chmod …` (PRD-062 "Missed").

An unreviewed partial fix for the nested-`for` case: `<git common dir>/pa-bootstrap/results/PRD-063-unlanded.patch`.
