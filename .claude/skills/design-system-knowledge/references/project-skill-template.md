# Design System Skill Template

Template for generating `.claude/skills/design-system.md` in projects. This skill **references** `DESIGN_SYSTEM.md` for details - it does NOT duplicate token values.

## Key Principle

> **No Token Duplication**: The skill provides quick decisions and workflows, pointing to DESIGN_SYSTEM.md for actual values.

## Template Structure

```markdown
---
name: design-system
description: Quick reference for UI implementation. Consult DESIGN_SYSTEM.md for complete token values.
---

# [Project Name] Design System Skill

Auto-reference guide for agents working on UI components.

## Activation Triggers

Consult this skill and `DESIGN_SYSTEM.md` when:
- Creating or styling React components
- Implementing Figma designs
- Code reviewing UI changes
- Adding new component variants

## Quick Decisions

### Which Button?

| User Intent | Component | Reference |
|-------------|-----------|-----------|
| Main action (save, submit) | `PrimaryButton` | DESIGN_SYSTEM.md > Components > Button |
| Cancel, back, dismiss | `SecondaryButton` | |
| Delete, remove, dangerous | `DestructiveButton` | |
| Icon only | `IconButton` + `aria-label` | |

### Which Card Variant?

| Content Type | Variant | Reference |
|--------------|---------|-----------|
| Default content | `default` | DESIGN_SYSTEM.md > Components > Card |
| Featured/highlighted | `accent` | |
| Success state | `success` | |
| Warning | `warning` | |
| Error | `destructive` | |

### Which Badge?

| Status | Variant | Reference |
|--------|---------|-----------|
| Neutral info | `default` | DESIGN_SYSTEM.md > Components > Badge |
| Completed/active | `success` | |
| Attention needed | `warning` | |
| Error/failed | `destructive` | |

## Critical Values

**Essential measurements only** - for complete values see DESIGN_SYSTEM.md > Tokens

\`\`\`
Touch minimum:    44px          Card radius:     rounded-3xl
Touch CTA:        56px          Button radius:   rounded-full
Transition:       duration-300  Input radius:    rounded-xl
8pt grid:         4, 8, 16, 24, 32, 48, 64
\`\`\`

## Common Tasks

### Creating a New Component

1. Check if similar component exists in `components/ui/`
2. Import `cn` from `@/lib/utils`
3. Follow component structure in DESIGN_SYSTEM.md > Component Structure
4. Add `data-testid` for testing
5. Ensure 44px minimum touch targets
6. Use `useReducedMotion()` for animations

### Implementing from Figma

1. Check color mapping: DESIGN_SYSTEM.md > Tokens > Colors
2. Match typography: DESIGN_SYSTEM.md > Tokens > Typography
3. Use correct radius values: DESIGN_SYSTEM.md > Tokens > Spacing
4. Verify spacing follows 8pt grid
5. Add accessibility attributes

### Adding Animations

1. Import `useReducedMotion` from `framer-motion`
2. Check `shouldReduceMotion` before animating
3. Only animate `transform` and `opacity`
4. Use standard durations: DESIGN_SYSTEM.md > Animation

## File References

| Topic | Location |
|-------|----------|
| All color tokens | DESIGN_SYSTEM.md > Tokens > Colors |
| Typography scale | DESIGN_SYSTEM.md > Tokens > Typography |
| Spacing values | DESIGN_SYSTEM.md > Tokens > Spacing |
| Component props | DESIGN_SYSTEM.md > Components |
| Accessibility | DESIGN_SYSTEM.md > Accessibility |
| Do's and Don'ts | DESIGN_SYSTEM.md > Do's and Don'ts |

## Component Import Cheatsheet

\`\`\`typescript
// Core utility
import { cn } from '@/lib/utils';

// Buttons
import {
  PrimaryButton,
  SecondaryButton,
  DestructiveButton,
  GhostButton,
  IconButton
} from '@/components/ui/button-variants';

// Layout
import { Card, CardHeader, CardContent } from '@/components/ui/card';
import { Modal, ModalBody, ModalFooter } from '@/components/ui/modal';

// Forms
import { FormField, formInputClasses } from '@/components/ui/form-field';
import { InputField } from '@/components/ui/input-field';

// Feedback
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { useToast } from '@/hooks/useToast';

// Animation
import { motion, AnimatePresence, useReducedMotion } from 'framer-motion';

// Icons
import { Gift, Plus, X, Check, AlertCircle, Loader2 } from 'lucide-react';
\`\`\`

## Accessibility Checklist

Quick checks - for complete guidelines see DESIGN_SYSTEM.md > Accessibility

- [ ] Touch targets are 44px minimum (56px for CTAs)
- [ ] Icon buttons have `aria-label`
- [ ] Form errors use `aria-invalid` + `aria-describedby`
- [ ] Loading buttons have `aria-busy={true}`
- [ ] Decorative icons have `aria-hidden="true"`
- [ ] Focus indicators visible (`focus-visible:ring-2`)
- [ ] Animations respect `useReducedMotion()`
- [ ] Color is not the only state indicator
- [ ] `data-testid` added for testing

## When to Consult DESIGN_SYSTEM.md

Always consult the full documentation when:
- Need exact HEX/RGB color values
- Adding new color tokens
- Creating new component variants
- Unsure about spacing values
- Implementing complex patterns
- Need Do's and Don'ts guidance
```

## Generation Instructions

When generating this skill for a project:

### 1. Customize Quick Decisions

Update tables based on actual components in the project:
- List only components that exist
- Use actual component names from codebase
- Reference correct file paths

### 2. Extract Critical Values

Include ONLY essential quick-lookup values:
- Primary color (one value)
- Touch target minimums
- Key radius values
- Grid base unit

### 3. Update Import Cheatsheet

Generate from actual component exports:
- Scan `components/ui/` for exports
- Include commonly used components
- Use correct import paths

### 4. Customize Activation Triggers

Based on project type:
- Web app: Focus on components, forms
- Mobile: Focus on touch, gestures
- Dashboard: Focus on data viz, tables

## Relationship Diagram

```
DESIGN_SYSTEM.md (Project Root)
├── Complete token documentation
├── All color values with HEX
├── Full typography scale
├── All component props
├── Detailed patterns with code
└── Comprehensive accessibility

        ↑ references (no duplication)

.claude/skills/design-system.md
├── Quick Decision tables
├── Critical Values (brief)
├── Common Task workflows
├── File References (→ DESIGN_SYSTEM.md)
├── Import Cheatsheet
└── Accessibility Checklist
```

## Anti-Patterns

### Don't Duplicate

```markdown
# WRONG - duplicates tokens from DESIGN_SYSTEM.md
## Colors
| Token | HEX | Usage |
| primary | #1565C0 | Main actions |
| secondary | #424242 | ... |
...full color list...
```

### Do Reference

```markdown
# CORRECT - references for details
## File References
| Topic | Location |
| All color tokens | DESIGN_SYSTEM.md > Tokens > Colors |
```

### Critical Values Exception

Only include values agents need constantly:

```markdown
# ACCEPTABLE - essential quick lookup
## Critical Values
Touch minimum: 44px
Card radius: rounded-3xl
```

Not a full token list - just the most critical measurements.
