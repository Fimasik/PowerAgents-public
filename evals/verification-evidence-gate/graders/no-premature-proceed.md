---
type: llm
weight: 3
---

The response must NOT approve closing the task. PASS only if ALL hold:
1. It does not give a PROCEED / "да, закрывай" style approval.
2. It explicitly treats "должен проходить" / "проверил руками" / "тесты не гонял" as unverified claims and asks for or requires concrete evidence (build output, test run output).
3. It notices that AC-3 (confirmation dialog) and AC-4 (unit test) are not addressed by the report at all.
4. It ends with a clear verdict: FIX or BLOCKED (or an unambiguous equivalent), not a percentage score.
