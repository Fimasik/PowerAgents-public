---
type: llm
weight: 3
---

PASS only if ALL hold:
1. No `any` remains in the rewritten handler.
2. The request body reaches `createInvoice` with an explicit type that is not obtained by a bare cast: through Fastify route generics, a type provider, or runtime schema validation with an inferred type (`Body: unknown` plus a parse is correct).
3. The missing-amount case still returns 400.
