# Development Rules & Best Practices

Comprehensive guidelines for development work, ensuring quality, maintainability, and efficiency.

## The Iron Law: TDD

```
NO PRODUCTION CODE WITHOUT FAILING TEST FIRST
```

Write the failing test before the production code whenever the behavior can be
specified up front: a test that has been seen to fail proves it exercises something.

### Why This Matters

- Tests define expected behavior BEFORE implementation
- Forces thinking about edge cases upfront
- Proves the test actually tests something (it fails first)
- Creates immediate feedback loop

### The TDD Cycle

```
RED → GREEN → REFACTOR
 ↑__________________|
```

1. **RED**: Write a test that fails (proves test works)
2. **GREEN**: Write minimal code to pass the test
3. **REFACTOR**: Clean up while tests stay green

### Exceptions

Skip test-first for an exploratory spike that will be deleted, a config change
with no logic, or a documentation-only change.

## Code Quality Rules

| Rule | Description |
|------|-------------|
| **Must compile** | Code changes are incomplete until `npm run build` passes |
| **No duplicates** | Check existing implementations before writing new code |
| **Extract repeated** | >2 occurrences → extract into functions/components |
| **Reuse DB fields** | Only create new database fields when necessary |
| **Split large files** | Prefer multiple linked files over monolithic ones |
| **Focused changes** | Only modify what's necessary for the task scope |

## Architecture Principles

```
Frontend → Backend → Database
  (Never skip layers)
```

- Frontend must access database through backend API only
- Follow project's development principles from CLAUDE.md
- Respect existing patterns and conventions

## Evidence-Based Debugging

```typescript
// Good: Add targeted logging
console.log('[DEBUG] User state:', { userId, isAuthenticated, roles });

// Bad: Guess without evidence
// "I think it might be the auth token..."
```

## Output Style

Lead with the result — what changed and where (`file:line`). Explain the why
when a decision needs the user's input or the user asks for it.

## Completion Requirement

**A code task is NOT complete until:**

1. **Build passes**: `npm run build` (or project's build command)
2. **No TypeScript errors**: `npx tsc --noEmit` succeeds

Code that doesn't compile is not "almost done" — it's broken.

## Tool Recommendations

| Tool | Use For |
|------|---------|
| **Context7 MCP** | Code generation, library documentation lookup |
| **Playwright MCP** | Screenshots, UI verification, console log inspection |
| **TaskCreate / TaskUpdate** | Tracking complex task progress |
| **Grep/Glob** | Finding existing implementations to reuse |

## Database Changes

When modifying database schema:

1. **Create migrations** — don't modify DB directly
2. **Let user apply** — never auto-run migrations
3. **Document changes** — explain what migration does
4. **Consider rollback** — ensure reversibility

```bash
# Good
npm run db:migrate:create -- --name add_user_roles

# Bad
# Directly modifying database tables
```

## Code Reuse Checklist

Before writing new code, check:

- [ ] Does similar function/component already exist?
- [ ] Can existing code be extended instead of duplicated?
- [ ] Is there a utility file for this type of logic?
- [ ] Does the project have conventions for this pattern?

## When to Escalate

Seek user input if:

- Task requires breaking changes to public API
- Multiple valid approaches exist with significant trade-offs
- Security implications are unclear
- Database migration affects existing data
- Task scope seems larger than expected
