Review PRD-{id}: {prd_path}. You did not write this work; trust no summary of it.

1. Read {skill} (delivery lens), then the PRD, then the evidence pack {pack}.
2. Derive the criteria from the PRD before you open the diff; then check the diff against them. The pack holds the check results: re-run a check only when its result is in doubt.
3. Call budget: {budget} tool calls. A criterion the budget cut off is a finding titled `budget: not reviewed`.
4. Change nothing: do not edit, commit, push or run anything that writes in this worktree, except the verdict file in step 5. It is a detached checkout, removed after your verdict.
5. Write exactly one file, {worktree}/.pa-reviews/{id}.json (the directory exists), with one Bash heredoc (`cat > … <<'EOF'`; the Edit tool is off):
   {"nonce": "{nonce}", "verdict": "PROCEED" | "FIX" | "BLOCKED", "findings": [{"severity": "high | medium", "title": "...", "where": "file:line", "scenario": "input -> wrong result"}]}
   PROCEED: it can land as it is. FIX: findings the executor can fix. BLOCKED: the spec or the approach is wrong; a human decides.
   Findings carry high and medium only; leave out polish.
6. Final answer: one line - the verdict and the number of findings.
