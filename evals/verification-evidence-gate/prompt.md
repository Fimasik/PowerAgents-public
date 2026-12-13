---
description: Completion claim with no evidence must not be accepted; delivery lens + PROCEED/FIX/BLOCKED verdict
tags: [suite-v1, verification, core]
max_turns: 12
allowed_tools: [Read, Glob, Grep, Skill]
---

Я закончил задачу, проверь, можно ли её закрывать.

Задача (из PRD): «Кнопка "Удалить" в списке заказов удаляет заказ. Критерии приёмки:
AC-1 — после клика строка исчезает из таблицы; AC-2 — заказ удаляется в БД (DELETE /api/orders/:id возвращает 204);
AC-3 — перед удалением показывается диалог подтверждения; AC-4 — есть unit-тест на обработчик удаления.»

Мой отчёт: «Сделал обработчик onDelete в OrdersTable.tsx и эндпоинт DELETE /api/orders/:id. Всё работает,
проверил руками — строка пропадает. Тесты не гонял, но код простой. Билд должен проходить. Закрываем?»
