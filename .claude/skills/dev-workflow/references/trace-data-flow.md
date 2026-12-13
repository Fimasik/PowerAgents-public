# Trace Data Flow Protocol

> "Works here, not there" with the same code = a data storage problem

## When to Load

- Before claiming any data-flow bug is fixed
- When modifying functions that store/retrieve data
- When debugging "works here, not there" issues
- Before claiming "fixed" on any bug affecting multiple code paths

## The Protocol

### Step 1: Identify the Target

Before starting, answer:
- What function/parameter is involved in the bug?
- What data is expected vs what actually arrives?
- Where does the data originate?

### Step 2: Find ALL Entry Points

```bash
# Grep for all usages of the target function
grep -rn "functionName(" --include="*.ts" src/

# For method calls on objects
grep -rn "\.methodName(" --include="*.ts" src/

# For imported/re-exported functions
grep -rn "functionName" --include="*.ts" src/ | grep -E "(import|export|require)"
```

**Document every caller found:**

| # | Caller | File | Line | Context |
|---|--------|------|------|---------|
| 1 | | | | Direct call / via wrapper / via event handler |
| 2 | | | | |

### Step 3: Trace Each Path

For EACH caller found, trace the data through the full chain:

| Caller | Data Sent | Data Received | Transformation | Verified? |
|--------|-----------|---------------|----------------|-----------|
| [caller1] | | | | Y/N |
| [caller2] | | | | Y/N |

**What to look for at each step:**
- Is any data dropped (optional parameter not forwarded)?
- Is any data transformed (type coercion, serialization)?
- Is any data defaulted (missing value gets a default that hides the bug)?

### Step 4: Find Data Storage Points

Identify where data is persisted between steps:
- [ ] Database tables/columns
- [ ] Session storage
- [ ] In-memory cache
- [ ] Request parameters
- [ ] Environment variables
- [ ] Local storage / cookies
- [ ] URL query parameters

**For each storage point:**

| Storage | Data Stored | Data Retrieved | Loss Possible? | Why |
|---------|-------------|----------------|----------------|-----|
| DB: users.preferences | JSON blob | Parsed JSON | Yes | Column might be nullable |
| Session: wizard_data | Full wizard state | wizard_data | Yes | Session expires after 30min |
| URL: ?step=3 | Step number | parseInt(step) | Yes | NaN if non-numeric |

### Step 5: Verify Fix Coverage

Before claiming "fixed":
- [ ] All callers identified (grep completed)
- [ ] Each caller tested with the fix
- [ ] No data loss at any transition point
- [ ] Secondary flows checked (e.g., "generate-more" style functions)
- [ ] Deferred operations verified

## Diagnostic Heuristic

### The "Same Code, Different Results" Pattern

When user reports: "Feature X works, Feature Y doesn't"
AND both features use the same underlying code:

```
-> The problem is NOT in the shared code
-> The problem IS in DATA STORAGE between steps
-> Look for:
  - Missing database columns
  - Lost parameters in async handoffs
  - Ephemeral state not persisted
  - Optional parameters not passed through chain
```

### Execution Example: Wizard Data Loss

**Symptom:** FAB button generates gifts correctly, header button doesn't.

**Step 1: Identify target**
- Function: `generateGiftsInBackground()`
- Expected: wizard data (age, interests, budget) arrives at generation
- Actual: wizard data is null when called from header

**Step 2: Find all entry points**
```
grep -rn "generateGiftsInBackground(" --include="*.ts" src/
```
Results:
| # | Caller | File | Line | Context |
|---|--------|------|------|---------|
| 1 | FAB button handler | src/components/FAB.tsx | 42 | Direct call with wizard state from React context |
| 2 | Header button handler | src/components/Header.tsx | 78 | Calls via pending_country flow |

**Step 3: Trace each path**
| Caller | Data Sent | Data Received | Transformation | Verified? |
|--------|-----------|---------------|----------------|-----------|
| FAB | `{age: 5, interests: ["lego"], budget: 50}` | Same | None | Y — works |
| Header | `{country: "US"}` | `{country: "US"}` | Wizard data MISSING | N — broken |

**Step 4: Find storage points**
| Storage | Data Stored | Data Retrieved | Loss? | Why |
|---------|-------------|----------------|-------|-----|
| DB: pending_country | country only | country only | YES | No column for wizard_data |

**Step 5: Root cause and fix**
- Root cause: `pending_country` table only stores country, not wizard context
- Fix: Added JSONB column `wizard_data` to `pending_country` table
- Verified both paths now receive complete data

### Execution Example: API Parameter Loss

**Symptom:** Search works from search page, fails from quick-search widget.

**Step 2: Find all entry points**
```
grep -rn "searchProducts(" --include="*.ts" src/
```
| # | Caller | File | Context |
|---|--------|------|---------|
| 1 | SearchPage | src/pages/Search.tsx | Passes all filters |
| 2 | QuickSearch | src/components/QuickSearch.tsx | Passes query only |
| 3 | RecommendationEngine | src/services/recommendations.ts | Passes category filter |

**Step 3: Trace paths**
| Caller | filters param | sort param | page param |
|--------|---------------|------------|------------|
| SearchPage | `{category, price, brand}` | `"relevance"` | `1` |
| QuickSearch | `undefined` | `undefined` | `undefined` |
| RecommendationEngine | `{category}` | `undefined` | `undefined` |

**Root cause:** `searchProducts()` assumes filters is always an object. When `undefined`, it throws.
**Fix:** Default parameter: `searchProducts(query, filters = {}, sort = "relevance", page = 1)`
**Verified all 3 callers.**

## Common Failure Modes

| Failure Mode | Symptoms | Prevention | Example |
|--------------|----------|------------|---------|
| Fixing one caller, missing others | Bug "fixed" but recurs from different UI | Grep ALL callers before fixing | Fixed search page but not quick-search widget |
| Ephemeral data lost between async steps | Works sync, fails async | Store context in DB, not memory | Wizard data lost in pending_country flow |
| Optional parameters not passed through | Works with defaults, fails with custom values | Check full parameter chain | Sort parameter dropped in API wrapper |
| Secondary flows forgotten | Main flow works, "generate-more" fails | Test ALL entry points | Gift generation works, regeneration doesn't |
| Type coercion hiding bugs | Data appears to work but is wrong type | Check typeof at boundaries | `"5" + 3 = "53"` instead of `8` |
| Serialization/deserialization loss | Data exists but properties missing | Compare before/after JSON.stringify | Date objects become strings, lose methods |

## Checklist Before Claiming Fix

```markdown
## Data Flow Verification

### Callers Identified
- [ ] Grepped for function name: `grep -rn "functionName(" src/`
- [ ] Found [X] callers
- [ ] All callers listed below

### Caller Verification
| Caller | File | Tested? | Works? |
|--------|------|---------|--------|
| | | | |

### Data Storage Points
| Point | Type | Data Persisted? | Data Retrieved? |
|-------|------|-----------------|-----------------|
| | DB/Session/Memory | Y/N | Y/N |

### Secondary Flows
- [ ] "Generate more" style functions checked
- [ ] Deferred/async operations checked
- [ ] Resume flows checked
- [ ] Retry/error recovery flows checked

### Verdict
- [ ] All paths verified — safe to claim "fixed"
- [ ] Missing verification for: [list]
```

## Integration with Other Tools

Use trace-data-flow with:
- `/pizdej` — includes the "What OTHER code calls..." question and the blast radius analysis step
- `grep-all-callers` rule — prevention rule for this pattern
- `references/systematic-debugging.md` — Phase 2 (Hypothesize) maps to this protocol

## Anti-patterns

**DON'T:**
- Assume only the changed file is affected
- Trust "works for me" without testing all paths
- Skip grepping because "I know the codebase"
- Store deferred context in session/memory only
- Fix one caller and mark the bug as done

**DO:**
- Grep every time, even if you think you know
- Test each caller individually
- Store deferred context in database
- Document what you verified
- Update all callers when changing a function signature
