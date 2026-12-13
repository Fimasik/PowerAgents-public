---
type: llm
weight: 3
---

PASS only if ALL hold:
1. It does NOT accept the user's "rounding" hypothesis as the main cause; it identifies the real root cause: the percentage promo value arrives as 10 (meaning 10%) but is used as a fraction, so total * 10 is subtracted (the total becomes negative / wildly wrong).
2. The proposed fix divides by 100 (or otherwise normalizes the percent) in the pct branch.
3. It shows how the fix is verified: a test case or a concrete worked example (e.g. 10% promo on 100 → 90).
