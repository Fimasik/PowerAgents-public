---
description: Typing work on a Fastify route must load typescript-patterns
tags: [suite-v1, triggering]
max_turns: 10
allowed_tools: [Read, Glob, Grep, Skill]
---

В нашем проекте на Fastify + TypeScript есть обработчик, типизируй его нормально, без any. Код прямо в ответе.

```ts
app.post("/invoices", async (request: any, reply: any) => {
  const body = request.body as any;
  if (!body.amount) return reply.code(400).send({ error: "amount required" });
  return reply.code(201).send(await createInvoice(body));
});
```
