---
id: PRD-001
status: ready
class: S
type: tooling
risk: low
needs: []
fixes: []
touch: [README.md]
created: 2026-12-08
---

# Fixture: every check passes

## Checks
```json
{"checks": [
 {"id": "AC1", "ac": "GIVEN a shell WHEN true runs THEN it exits 0", "cmd": "true"},
 {"id": "M1", "ac": "GIVEN a human WHEN they look THEN it is fine", "manual": "look at the screen"},
 {"id": "G1", "kind": "guard", "ac": "the shell works", "cmd": "true"}
]}
```
