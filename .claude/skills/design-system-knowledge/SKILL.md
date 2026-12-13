---
name: design-system-knowledge
description: Use when building or restyling UI components, or creating a design system ("сверстай компонент", "поправь стили", "make it accessible"). Tailwind, accessibility and mobile-first rules, DESIGN_SYSTEM.md and report templates. For a new landing page use minimalist-landing-page.
---

# Design System Knowledge

Mobile-first responsive design, accessibility standards, and Tailwind CSS patterns.

## Quick Decisions

### Which Button?
| User Intent | Component | Why |
|-------------|-----------|-----|
| Main action (save, submit) | `PrimaryButton` | High emphasis, one per context |
| Cancel, back | `SecondaryButton` | Medium emphasis |
| Delete, dangerous | `DestructiveButton` | Red, clear warning |
| Tertiary | `GhostButton` | Low visual weight |
| Icon only | `IconButton` + `aria-label` | Accessibility required |

### Which Card/Badge Variant?
| State | Variant |
|-------|---------|
| Default | `default` |
| Featured/highlighted | `accent` |
| Success/completed | `success` |
| Warning/attention | `warning` |
| Error/failed | `destructive` |

## Critical Values

```
Touch minimum:    44px          Card radius:     rounded-3xl
Touch CTA:        56px          Button radius:   rounded-full
Transition:       duration-300  Input radius:    rounded-xl
8pt grid:         4, 8, 16, 24, 32, 48, 64
Contrast text:    4.5:1         Contrast UI:     3:1
```

## Common Tasks

### Creating a Component
1. Import `cn` from `@/lib/utils`
2. Use existing UI from `@/components/ui/`
3. Follow 8pt spacing grid
4. Add `data-testid` for testing
5. Use `useReducedMotion()` for animations
6. Ensure 44px minimum touch targets

### Styling Existing Component
1. Check if design system component exists
2. Use semantic colors (`bg-primary` not `bg-[#1565C0]`)
3. Verify 44px touch targets
4. Add hover/focus states

## Mobile-First Patterns

### Breakpoints
```typescript
sm: 640px | md: 768px | lg: 1024px | xl: 1280px

// Always start mobile, add responsive
<div className="
  flex flex-col gap-4 p-4        // Mobile
  md:flex-row md:gap-6 md:p-6    // Tablet
  lg:gap-8 lg:p-8                // Desktop
">
```

### Touch Targets
```typescript
<button className="min-h-[44px] min-w-[44px] p-3 touch-manipulation">

// Icon button
<button aria-label="Close" className="p-3 rounded-full">
  <XIcon className="w-5 h-5" aria-hidden="true" />
</button>
```

## Accessibility (WCAG AA)

### Essentials
| Context | Requirement |
|---------|-------------|
| Normal text | 4.5:1 contrast |
| Large text (18px+) | 3:1 contrast |
| UI components | 3:1 contrast |
| Touch targets | 44px minimum |
| Focus | Visible ring indicator |

### Key Patterns
```typescript
// Focus indicator
className="focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"

// Icon button
<button aria-label="Delete"><TrashIcon aria-hidden="true" /></button>

// Form error
<input aria-invalid={!!error} aria-describedby="error-id" />
<p id="error-id" role="alert">{error}</p>

// Loading
<button aria-busy={isLoading} disabled={isLoading}>

// Live region
<div aria-live="polite" aria-atomic="true">{notification}</div>

// Reduced motion
className="transition-transform motion-reduce:transition-none"
```

## Tailwind Patterns

### cn() Utility
```typescript
import { cn } from '@/lib/utils';
<div className={cn('base', condition && 'conditional', className)}>
```

### Responsive Grid
```typescript
<div className="grid gap-4 grid-cols-1 sm:grid-cols-2 lg:grid-cols-3">
```

### Container
```typescript
<div className="w-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
```

### Form Input
```typescript
<div className="space-y-1">
  <label htmlFor="name" className="text-sm font-medium">Name</label>
  <input
    id="name"
    className={cn(
      'w-full rounded-md border px-3 py-2',
      'border-gray-300 focus:border-blue-500 focus:ring-1',
      error && 'border-red-500'
    )}
  />
  {error && <p className="text-sm text-red-600">{error}</p>}
</div>
```

### Loading States
```typescript
// Skeleton
<div className="animate-pulse">
  <div className="h-4 bg-gray-200 rounded w-3/4 mb-2" />
</div>

// Button loading
<button disabled={isLoading}>
  {isLoading ? <><Loader2 className="animate-spin mr-2" />Loading...</> : 'Submit'}
</button>
```

## Design Tokens

### Spacing (8pt Grid)
| Token | Value | Usage |
|-------|-------|-------|
| 2 | 8px | Default gap |
| 4 | 16px | Card padding |
| 6 | 24px | Section spacing |
| 8 | 32px | Large gaps |

### Typography
```typescript
<h1 className="text-3xl md:text-4xl font-bold">Page Title</h1>
<h2 className="text-2xl md:text-3xl font-semibold">Section</h2>
<h3 className="text-xl font-semibold">Card Title</h3>
<p className="text-base">Body</p>
<small className="text-sm text-gray-500">Caption</small>
```

### Shadows
```typescript
shadow-sm   // Subtle lift
shadow      // Cards
shadow-md   // Dropdowns
shadow-lg   // Modals
```

## Animation Performance

### GPU-Accelerated Only
Only animate these properties for 60fps smooth animation:
- `transform` (translate, scale, rotate)
- `opacity`

### NEVER Animate
These cause expensive layout reflows:
- `width`, `height`
- `margin`, `padding`
- `top`, `left`, `right`, `bottom`

### Anti-Patterns
```typescript
// BAD - causes reflow
className="transition-all"
<motion.div animate={{ height: 100 }} />

// GOOD - GPU accelerated
className="transition-transform transition-opacity"
<motion.div animate={{ scaleY: 1 }} style={{ transformOrigin: 'top' }} />
```

### Timing
- Micro-interactions: 150-300ms
- Use spring physics: `transition={{ type: "spring", stiffness: 400, damping: 17 }}`
- Always respect reduced motion: `motion-reduce:transition-none`

## Core Imports
```typescript
import { cn } from '@/lib/utils';
import { PrimaryButton, SecondaryButton, DestructiveButton } from '@/components/ui/button-variants';
import { Card, CardHeader, CardContent } from '@/components/ui/card';
import { motion, useReducedMotion } from 'framer-motion';
import { Gift, Plus, X, Loader2 } from 'lucide-react';
```

## Implementation Checklist

- [ ] Touch targets: 44px minimum
- [ ] Icon buttons: have `aria-label`
- [ ] Focus: visible ring indicators
- [ ] Contrast: 4.5:1 text, 3:1 UI
- [ ] Motion: respects `useReducedMotion()`
- [ ] Forms: `aria-invalid` + `aria-describedby` for errors
- [ ] Loading: `aria-busy={true}` on buttons
- [ ] Mobile-first: default styles work on small screens
- [ ] `data-testid`: added for testing


## Reference Files (progressive disclosure)

MANDATORY ROUTING: before executing a task in this domain, use the Read tool on the matching references/ file below — the hub overview alone is NOT sufficient for execution. Do not preload files the task does not need.

| File | When to read |
|------|--------------|
| `references/design-system-template.md` | DESIGN_SYSTEM.md generation template |
| `references/project-skill-template.md` | Project design-system skill template (--with-skill) |
| `references/implementation-report-template.md` | Design-to-code implementation report template |
