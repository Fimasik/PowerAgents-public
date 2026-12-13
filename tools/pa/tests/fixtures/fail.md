---
id: PRD-002
status: ready
class: S
type: tooling
risk: low
needs: []
fixes: []
touch: [README.md]
created: 2026-12-08
---

# Fixture: one new check fails

## Checks
```json
{"checks": [
 {"id": "AC1", "ac": "GIVEN a shell WHEN false runs THEN it exits 0 (it does not)", "cmd": "false"},
 {"id": "M1", "ac": "GIVEN a human WHEN they look THEN it is fine", "manual": "look at the screen"},
 {"id": "G1", "kind": "guard", "ac": "the shell works", "cmd": "true"}
]}
```
