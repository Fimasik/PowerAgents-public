# Feature Specification Template

Standard template for feature planning and technical specifications.

## Template Structure

```markdown
# Feature: [Feature Name]

**Status**: Draft | In Review | Approved | In Progress | Done
**Author**: [Name]
**Date Created**: YYYY-MM-DD
**Last Updated**: YYYY-MM-DD

---

## Overview

[2-3 paragraphs describing:
- What this feature does
- Why we're building it
- Who benefits from it]

---

## Problem Statement

### Current State

[How users accomplish this task today]

### Pain Points

1. [Specific pain point with impact]
2. [Specific pain point with impact]
3. [Specific pain point with impact]

### Desired State

[What we want to enable - the ideal experience]

---

## Goals

### Primary Goals

- [ ] [Measurable goal 1]
- [ ] [Measurable goal 2]

### Non-Goals

> Explicitly stating what this feature will NOT do.

- [What we're intentionally not building]
- [Scope limitation]
- [Future consideration]

---

## Success Metrics

| Metric | Current | Target | How Measured |
|--------|---------|--------|--------------|
| [Metric 1] | [X] | [Y] | [Method] |
| [Metric 2] | [X] | [Y] | [Method] |

---

## User Stories

### Story 1: [Title]

**As a** [user type]
**I want** [capability]
**So that** [benefit]

**Acceptance Criteria**:
- [ ] GIVEN [context] WHEN [action] THEN [result]
- [ ] GIVEN [context] WHEN [action] THEN [result]

**Priority**: Must Have | Should Have | Could Have
**Effort**: S | M | L | XL

---

### Story 2: [Title]

[Same structure as Story 1]

---

## Technical Design

### Architecture Overview

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Frontend  │────▶│     API     │────▶│  Database   │
│  (Next.js)  │     │  (Fastify)  │     │ (Postgres)  │
└─────────────┘     └─────────────┘     └─────────────┘
```

[Description of how components interact]

### API Changes

#### New Endpoints

```typescript
// POST /api/v1/[resource]
// Creates a new [resource]

Request:
{
  field1: string;
  field2: number;
}

Response (201):
{
  id: string;
  field1: string;
  field2: number;
  createdAt: string;
}

Errors:
- 400: Invalid input
- 401: Unauthorized
- 409: Conflict
```

#### Modified Endpoints

```typescript
// Changes to existing endpoint
```

### Database Changes

```sql
-- New tables
CREATE TABLE new_table (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  field1 VARCHAR(255) NOT NULL,
  field2 INTEGER,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- New indexes
CREATE INDEX idx_new_table_field1 ON new_table(field1);

-- Migrations
ALTER TABLE existing_table ADD COLUMN new_column VARCHAR(100);
```

### Component Changes

| Component | Type | Changes |
|-----------|------|---------|
| `ComponentA.tsx` | New | [Description] |
| `ComponentB.tsx` | Modified | [What changes] |
| `useHook.ts` | New | [Description] |

### State Management

[How state is managed, what stores/contexts are involved]

### External Dependencies

| Dependency | Purpose | Documentation |
|------------|---------|---------------|
| [Package] | [Why needed] | [Link] |

---

## Security Considerations

### Authentication

- [How users are authenticated for this feature]

### Authorization

- [What permissions are required]
- [How access control is enforced]

### Data Protection

- [Sensitive data handling]
- [Encryption requirements]

### Input Validation

- [What inputs need validation]
- [Validation rules]

---

## Performance Considerations

### Expected Load

- [Expected requests/minute]
- [Expected data volume]

### Optimizations

- [Caching strategy]
- [Query optimization]
- [Lazy loading]

### Monitoring

- [Key metrics to track]
- [Alerting thresholds]

---

## Testing Strategy

### Unit Tests

- [What to test at unit level]
- [Coverage target: X%]

### Integration Tests

- [API endpoint tests]
- [Database interaction tests]

### E2E Tests

- [Critical user flows to test]
- [Playwright scenarios]

### Manual Testing

- [Test cases requiring manual verification]

---

## Rollout Plan

### Phase 1: Development

- [ ] [Development milestone 1]
- [ ] [Development milestone 2]

### Phase 2: Testing

- [ ] Internal testing
- [ ] Staging deployment
- [ ] QA sign-off

### Phase 3: Release

- [ ] Production deployment
- [ ] Monitoring verification
- [ ] Documentation update

### Feature Flags (if applicable)

- Flag name: `feature_[name]`
- Default: disabled
- Rollout: [strategy]

---

## Open Questions

- [ ] [Question requiring decision]
- [ ] [Question requiring stakeholder input]
- [ ] [Technical uncertainty to resolve]

---

## Alternatives Considered

### Alternative 1: [Name]

**Description**: [What this approach involves]

**Pros**:
- [Advantage]

**Cons**:
- [Disadvantage]

**Why not chosen**: [Reason]

---

## Dependencies

### Technical Dependencies

- [ ] [API/service that must exist]
- [ ] [Package that must be installed]

### External Dependencies

- [ ] [Third-party service]
- [ ] [Team/stakeholder decision]

---

## Appendix

### Wireframes/Mockups

[Links or embedded images]

### Related Documents

- [Link to design doc]
- [Link to research]
- [Link to related feature spec]

### Glossary

| Term | Definition |
|------|------------|
| [Term] | [Definition] |
```

## When to Use This Template

- New feature development
- Significant architectural changes
- Features requiring cross-team coordination
- Features needing stakeholder approval

## Template Variants

### Quick Spec (Small Features)

Use abbreviated version with:
- Overview
- User Stories
- API Changes
- Testing Strategy

### Architecture Decision Record (ADR)

For pure technical decisions, focus on:
- Context
- Decision
- Consequences
- Alternatives Considered

## Review Checklist

Before marking as "In Review":

- [ ] All sections completed
- [ ] User stories have acceptance criteria
- [ ] API contracts defined
- [ ] Security considerations addressed
- [ ] Testing strategy documented
- [ ] Open questions listed
