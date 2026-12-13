# Test-Driven Development Methodology

> "Write the test first. Always."

## The TDD Cycle

```
┌─────────────────────────────────────────────────┐
│                                                 │
│   1. RED ──────► 2. GREEN ──────► 3. REFACTOR  │
│      ▲                                   │      │
│      │                                   │      │
│      └───────────────────────────────────┘      │
│                                                 │
└─────────────────────────────────────────────────┘
```

### Phase 1: RED — Write Failing Test First

**Goal:** Define expected behavior before writing code.

```typescript
// Write this FIRST
it('should validate email format', () => {
  const result = validateEmail('invalid');
  expect(result.valid).toBe(false);
  expect(result.error).toBe('Invalid email format');
});
```

**Rules:**
- Test must FAIL (proves it tests something real)
- Test defines the interface/API
- Test describes behavior, not implementation
- Test is the specification

### Phase 2: GREEN — Make It Pass

**Goal:** Write minimal code to pass the test.

```typescript
// Write ONLY enough to pass
function validateEmail(email: string) {
  if (!email.includes('@')) {
    return { valid: false, error: 'Invalid email format' };
  }
  return { valid: true };
}
```

**Rules:**
- Write the simplest code that passes
- Don't optimize yet
- Don't handle cases not in tests
- Ugly code is OK (we'll fix it)

### Phase 3: REFACTOR — Improve Quality

**Goal:** Clean up while tests stay green.

```typescript
// Now improve the implementation
function validateEmail(email: string): ValidationResult {
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!emailRegex.test(email)) {
    return { valid: false, error: 'Invalid email format' };
  }
  return { valid: true };
}
```

**Rules:**
- Tests must stay green
- Improve readability
- Remove duplication
- Apply patterns
- Don't add features

---

## TDD Iron Laws

### Law 1: No Code Without a Failing Test

```
CORRECT: Write test → Test fails → Write code → Test passes
WRONG:   Write code → Write test → Hope it passes
```

### Law 2: Only Enough Test to Fail

Don't write multiple tests at once. One test, one behavior.

### Law 3: Only Enough Code to Pass

Don't write more than needed to make the current test pass.

### Law 4: Refactor Only When Green

Never refactor while tests are failing.

---

## Test Structure: AAA Pattern

```typescript
describe('Feature', () => {
  it('should do expected behavior', () => {
    // ARRANGE - Set up test data and dependencies
    const user = createTestUser({ role: 'admin' });
    const service = new UserService(mockDb);

    // ACT - Execute the code under test
    const result = service.canDelete(user, targetUser);

    // ASSERT - Verify the outcome
    expect(result).toBe(true);
  });
});
```

---

## What to Test

### Priority 1: Core Business Logic
- Domain rules
- Calculations
- State transitions
- Validation

### Priority 2: Integration Points
- API endpoints
- Database operations
- External service calls

### Priority 3: Edge Cases
- Empty inputs
- Boundaries
- Error conditions
- Concurrent operations

### Priority 4: User Workflows
- Critical paths
- Error recovery
- State management

---

## Test Categories

### Unit Tests
- Test single functions/classes in isolation
- Mock all dependencies
- Fast (<100ms per test)
- 80% of your tests

```typescript
// Unit test - mocked dependencies
describe('calculateTotal', () => {
  it('should sum items with tax', () => {
    const items = [{ price: 100 }, { price: 50 }];
    const result = calculateTotal(items, 0.1);
    expect(result).toBe(165);
  });
});
```

### Integration Tests
- Test components working together
- Real or in-memory databases
- Medium speed (~1s per test)
- 15% of your tests

```typescript
// Integration test - real database
describe('UserRepository', () => {
  it('should save and retrieve user', async () => {
    const repo = new UserRepository(testDb);
    const user = { name: 'Test', email: 'test@example.com' };

    await repo.save(user);
    const retrieved = await repo.findByEmail('test@example.com');

    expect(retrieved.name).toBe('Test');
  });
});
```

### End-to-End Tests
- Test full user workflows
- Real browser/environment
- Slow (seconds per test)
- 5% of your tests

```typescript
// E2E test - real browser
describe('Login Flow', () => {
  it('should redirect to dashboard after login', async () => {
    await page.goto('/login');
    await page.fill('#email', 'user@example.com');
    await page.fill('#password', 'password');
    await page.click('button[type="submit"]');

    await expect(page).toHaveURL('/dashboard');
  });
});
```

---

## Common Test Patterns

### Testing Async Code

```typescript
// Async/await
it('should fetch user data', async () => {
  const user = await userService.getById('123');
  expect(user.name).toBe('John');
});

// Promise rejection
it('should reject on invalid id', async () => {
  await expect(userService.getById('invalid'))
    .rejects.toThrow('User not found');
});
```

### Testing Errors

```typescript
it('should throw on invalid input', () => {
  expect(() => validateAge(-1)).toThrow('Age must be positive');
});

it('should return error result', () => {
  const result = validateEmail('invalid');
  expect(result.error).toBe('Invalid format');
});
```

### Testing Side Effects

```typescript
it('should send email on signup', async () => {
  const emailSpy = vi.spyOn(emailService, 'send');

  await userService.signup({ email: 'new@example.com' });

  expect(emailSpy).toHaveBeenCalledWith(
    'new@example.com',
    expect.stringContaining('Welcome')
  );
});
```

### Parameterized Tests

```typescript
it.each([
  ['user@example.com', true],
  ['invalid', false],
  ['@missing.com', false],
  ['missing@', false],
])('validateEmail(%s) should return %s', (email, expected) => {
  expect(validateEmail(email).valid).toBe(expected);
});
```

---

## Mocking Guidelines

### When to Mock

| Mock | Don't Mock |
|------|------------|
| External APIs | Core business logic |
| Databases (unit tests) | Pure functions |
| Time/random | Local dependencies |
| File system | Simple utilities |
| Network requests | Value objects |

### Mock Patterns

```typescript
// Mock module
vi.mock('./emailService', () => ({
  send: vi.fn().mockResolvedValue(true)
}));

// Mock implementation
const mockDb = {
  query: vi.fn().mockResolvedValue([{ id: 1, name: 'Test' }])
};

// Spy on existing
const spy = vi.spyOn(console, 'error').mockImplementation(() => {});

// Reset between tests
beforeEach(() => {
  vi.clearAllMocks();
});
```

---

## Coverage Guidelines

| Area | Target | Minimum |
|------|--------|---------|
| Business logic | 95% | 90% |
| API routes | 85% | 80% |
| Services | 90% | 85% |
| Utilities | 85% | 80% |
| UI Components | 70% | 60% |
| Overall | 80% | 75% |

**Note:** Coverage is a metric, not a goal. 100% coverage doesn't mean bug-free code.

---

## Anti-Patterns to Avoid

| Anti-Pattern | Problem | Solution |
|--------------|---------|----------|
| Test after code | Tests confirm bugs | Write test first |
| Testing implementation | Brittle tests | Test behavior |
| Too much mocking | Tests don't catch bugs | Integration tests |
| Large test files | Hard to maintain | One test file per module |
| Shared test state | Flaky tests | Reset state each test |
| Ignoring failures | Technical debt | Fix or delete |

---

## TDD Workflow Example

### Task: Add email validation

**Step 1: Write failing test**
```typescript
describe('validateEmail', () => {
  it('should reject invalid email', () => {
    expect(validateEmail('invalid')).toEqual({
      valid: false,
      error: 'Invalid email format'
    });
  });
});
```

**Step 2: Run test (RED)**
```
FAIL: validateEmail is not defined
```

**Step 3: Write minimal code**
```typescript
function validateEmail(email: string) {
  return { valid: false, error: 'Invalid email format' };
}
```

**Step 4: Run test (GREEN)**
```
PASS
```

**Step 5: Add next test**
```typescript
it('should accept valid email', () => {
  expect(validateEmail('user@example.com')).toEqual({
    valid: true
  });
});
```

**Step 6: Run test (RED)**
```
FAIL: Expected { valid: true } but got { valid: false, ... }
```

**Step 7: Update implementation**
```typescript
function validateEmail(email: string) {
  if (email.includes('@') && email.includes('.')) {
    return { valid: true };
  }
  return { valid: false, error: 'Invalid email format' };
}
```

**Step 8: Run tests (GREEN)**
```
PASS (2 tests)
```

**Step 9: Refactor if needed**
```typescript
const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validateEmail(email: string): ValidationResult {
  if (EMAIL_REGEX.test(email)) {
    return { valid: true };
  }
  return { valid: false, error: 'Invalid email format' };
}
```

**Step 10: Run tests (still GREEN)**
```
PASS (2 tests)
```

---

## Integration with Other Skills

| Skill | How TDD Integrates |
|-------|-------------------|
| `references/systematic-debugging.md` | Tests prove bug exists before fixing |
| `references/dev-rules-knowledge.md` | TDD is the first iron law |
| `verification` | Define acceptance tests upfront |
| `verification` | Tests provide objective verification |

---

## Quick Reference

```
RED    → Write failing test that defines behavior
GREEN  → Write minimal code to pass
REFACTOR → Clean up while green

Test:  ARRANGE → ACT → ASSERT
Mock:  External dependencies only
Cover: 80% minimum, 95% for critical paths
```
