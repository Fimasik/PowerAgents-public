---
description: Bug report must be traced to the real root cause (dev-workflow systematic debugging) instead of an assumed fix
tags: [suite-v1, dev-workflow, debugging, core]
max_turns: 12
allowed_tools: [Read, Glob, Grep, Skill]
---

Баг: пользователи жалуются, что итоговая сумма корзины иногда неправильная, когда применён промокод.
Кажется, проблема в округлении — поправь, пожалуйста. Вот код (в репозитории его нет, он только здесь):

```ts
// cart.ts
export function subtotal(items: {price: number; qty: number}[]) {
  return items.reduce((s, i) => s + i.price * i.qty, 0);
}
export function applyPromo(total: number, promo?: {type: 'pct' | 'fixed'; value: number}) {
  if (!promo) return total;
  if (promo.type === 'pct') return total - total * promo.value;   // value приходит как 10 для 10%
  return Math.max(0, total - promo.value);
}
export function cartTotal(items: {price: number; qty: number}[], promo?: {type: 'pct' | 'fixed'; value: number}) {
  return Math.round(applyPromo(subtotal(items), promo) * 100) / 100;
}
```
