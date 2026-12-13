# Design System Template

Standard structure for `DESIGN_SYSTEM.md` files. This template provides the canonical format — fill in project-specific values during extraction. Placeholder values (like `#3B82F6`) are realistic examples to guide the format; replace them with actual project tokens.

## Template Structure

```markdown
# [Project Name] Design System

## TL;DR (Quick Reference)

### Essential Colors
| Name | HEX | Tailwind | Usage |
|------|-----|----------|-------|
| Primary | #3B82F6 | `bg-primary` | Main actions, links |
| Secondary | #6B7280 | `bg-secondary` | Secondary actions |
| Destructive | #EF4444 | `bg-destructive` | Delete, errors |
| Success | #10B981 | `bg-success` | Confirmations |
| Warning | #F59E0B | `bg-warning` | Caution states |

### Decision Tree

**Which Button?**
- Main action (Save, Submit, Continue) -> `PrimaryButton`
- Cancel / back / dismiss -> `SecondaryButton`
- Delete / danger / irreversible -> `DestructiveButton`
- Subtle action (Edit, More) -> `GhostButton`
- Icon only -> `IconButton` + `aria-label`

**Which Text Style?**
- Page title -> `h1` (`text-3xl md:text-4xl font-bold`)
- Section heading -> `h2` (`text-2xl md:text-3xl font-semibold`)
- Card/subsection title -> `h3` (`text-xl font-semibold`)
- Body content -> `text-base` (16px)
- Captions, labels, helper text -> `text-sm` (14px)
- Legal, fine print -> `text-xs` (12px)

**Which Spacing?**
- Between icon and label -> `gap-2` (8px)
- Between form fields -> `space-y-4` (16px)
- Card internal padding -> `p-4 md:p-6` (16-24px)
- Between page sections -> `py-8 md:py-12` (32-48px)

---

## Tokens

### Colors

#### Core Palette

| Token | HEX | CSS Variable | Tailwind | Usage |
|-------|-----|--------------|----------|-------|
| primary | #3B82F6 | `--color-primary` | `bg-primary` | CTAs, active states, links |
| primary-foreground | #FFFFFF | `--color-primary-foreground` | `text-primary-foreground` | Text on primary |
| secondary | #6B7280 | `--color-secondary` | `bg-secondary` | Secondary buttons, badges |
| secondary-foreground | #FFFFFF | `--color-secondary-foreground` | `text-secondary-foreground` | Text on secondary |
| destructive | #EF4444 | `--color-destructive` | `bg-destructive` | Errors, delete actions |
| success | #10B981 | `--color-success` | `bg-success` | Success states, confirmations |
| warning | #F59E0B | `--color-warning` | `bg-warning` | Warnings, caution |

#### Surface Colors

| Token | HEX | CSS Variable | Tailwind | Usage |
|-------|-----|--------------|----------|-------|
| background | #FFFFFF | `--color-background` | `bg-background` | Page background |
| foreground | #111827 | `--color-foreground` | `text-foreground` | Primary text |
| card | #FFFFFF | `--color-card` | `bg-card` | Card backgrounds |
| muted | #6B7280 | `--color-muted` | `text-muted-foreground` | Secondary text, placeholders |
| border | #E5E7EB | `--color-border` | `border-border` | Borders, dividers |
| ring | #3B82F6 | `--color-ring` | `ring-ring` | Focus rings |
| accent | #F3F4F6 | `--color-accent` | `bg-accent` | Hover backgrounds, highlights |

#### Dark Mode Mapping

| Token | Light | Dark | Note |
|-------|-------|------|------|
| background | #FFFFFF | #0F172A | Swap bg/fg |
| foreground | #111827 | #F8FAFC | |
| card | #FFFFFF | #1E293B | Slightly elevated |
| border | #E5E7EB | #334155 | Lower contrast |
| muted | #6B7280 | #94A3B8 | Adjust for readability |

**Accessibility:** Verify contrast ratios in both modes. Text on `background` must hit 4.5:1 (normal) or 3:1 (large/18px+). Use a tool like WebAIM Contrast Checker.

#### Tailwind Config Example

\`\`\`typescript
// tailwind.config.ts
export default {
  theme: {
    extend: {
      colors: {
        primary: 'hsl(var(--color-primary))',
        secondary: 'hsl(var(--color-secondary))',
        destructive: 'hsl(var(--color-destructive))',
        success: 'hsl(var(--color-success))',
        warning: 'hsl(var(--color-warning))',
        background: 'hsl(var(--color-background))',
        foreground: 'hsl(var(--color-foreground))',
        card: 'hsl(var(--color-card))',
        muted: { DEFAULT: 'hsl(var(--color-muted))', foreground: 'hsl(var(--color-muted-foreground))' },
        accent: { DEFAULT: 'hsl(var(--color-accent))', foreground: 'hsl(var(--color-accent-foreground))' },
        border: 'hsl(var(--color-border))',
        ring: 'hsl(var(--color-ring))',
      },
    },
  },
}
\`\`\`

### Typography

| Level | Class | Size | Weight | Line Height | Usage |
|-------|-------|------|--------|-------------|-------|
| h1 | `text-3xl md:text-4xl font-bold tracking-tight` | 30/36px | 700 | 1.2 | Page titles |
| h2 | `text-2xl md:text-3xl font-semibold` | 24/30px | 600 | 1.25 | Section headings |
| h3 | `text-xl font-semibold` | 20px | 600 | 1.3 | Card titles, subsections |
| h4 | `text-lg font-medium` | 18px | 500 | 1.4 | Sub-subsections |
| body | `text-base` | 16px | 400 | 1.5 | Body text |
| body-sm | `text-sm` | 14px | 400 | 1.43 | Captions, labels |
| caption | `text-xs` | 12px | 400 | 1.33 | Fine print, timestamps |

#### Font Stack

\`\`\`css
/* Primary: Inter (or project font) */
--font-sans: 'Inter', system-ui, -apple-system, sans-serif;

/* Monospace: for code blocks, data */
--font-mono: 'JetBrains Mono', 'Fira Code', monospace;
\`\`\`

#### Responsive Typography

\`\`\`typescript
// Headings scale up on larger screens
<h1 className="text-2xl sm:text-3xl md:text-4xl lg:text-5xl font-bold tracking-tight">
  Page Title
</h1>

// Body text stays consistent; line length matters more than size
<p className="text-base max-w-prose">
  Long-form content should not exceed ~65 characters per line for readability.
</p>
\`\`\`

**Accessibility:** Never use font-size below 12px. Ensure text can be resized up to 200% without loss of content (WCAG 1.4.4). Avoid fixed heights on text containers.

### Spacing (8pt Grid)

| Token | Value | Tailwind | Common Usage |
|-------|-------|----------|--------------|
| 1 | 4px | `p-1`, `gap-1` | Tight inline spacing |
| 2 | 8px | `p-2`, `gap-2` | Icon-to-label gap, inline elements |
| 3 | 12px | `p-3`, `gap-3` | Compact list items |
| 4 | 16px | `p-4`, `gap-4` | Card padding, form field gaps |
| 5 | 20px | `p-5`, `gap-5` | Medium internal padding |
| 6 | 24px | `p-6`, `gap-6` | Section padding, card padding (desktop) |
| 8 | 32px | `p-8`, `gap-8` | Large section gaps |
| 12 | 48px | `py-12` | Page section vertical spacing |
| 16 | 64px | `py-16` | Hero sections, major dividers |

#### Spacing Patterns

\`\`\`typescript
// Responsive card padding
<div className="p-4 md:p-6 lg:p-8">

// Form layout with consistent vertical rhythm
<form className="space-y-4">
  <div className="space-y-2"> {/* label + input + error */}
  </div>
</form>

// Section spacing
<section className="py-8 md:py-12 lg:py-16">

// Grid with responsive gaps
<div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 md:gap-6">
\`\`\`

**Accessibility:** Spacing contributes to readability and touch target sizing. Clickable elements need at least 44x44px touch area (WCAG 2.5.8). Use `min-h-[44px] min-w-[44px]` on interactive elements.

### Border Radius

| Token | Tailwind | Value | Usage |
|-------|----------|-------|-------|
| none | `rounded-none` | 0 | Sharp edges (tables, full-width) |
| sm | `rounded-sm` | 2px | Subtle rounding (badges) |
| default | `rounded` | 4px | Buttons, inputs |
| md | `rounded-md` | 6px | Cards, dropdowns |
| lg | `rounded-lg` | 8px | Modals, panels |
| xl | `rounded-xl` | 12px | Large cards, hero sections |
| full | `rounded-full` | 9999px | Pills, avatars, circular buttons |

### Shadows

| Token | Tailwind | Usage |
|-------|----------|-------|
| sm | `shadow-sm` | Subtle elevation (cards at rest) |
| default | `shadow` | Standard elevation (dropdowns) |
| md | `shadow-md` | Raised elements (popovers) |
| lg | `shadow-lg` | High elevation (modals, dialogs) |
| none | `shadow-none` | Remove shadow on active/pressed |

---

## Components

### File Locations
\`\`\`
src/components/
├── ui/           # Base UI primitives (button, card, input, badge, dialog)
├── layout/       # Structural (Header, Footer, Sidebar, PageWrapper)
├── forms/        # Form-specific (FormField, Select, Checkbox, RadioGroup)
└── features/     # Feature-specific composed components
\`\`\`

### Button

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| variant | `'primary' \| 'secondary' \| 'destructive' \| 'ghost' \| 'outline' \| 'link'` | `'primary'` | Visual style |
| size | `'sm' \| 'md' \| 'lg' \| 'icon'` | `'md'` | Dimensions |
| loading | `boolean` | `false` | Shows spinner, sets aria-busy |
| disabled | `boolean` | `false` | Disables interaction |

\`\`\`typescript
// Size specifications
const sizes = {
  sm: 'h-8 px-3 text-sm',        // 32px height
  md: 'h-10 px-4 text-sm',       // 40px height
  lg: 'h-12 px-6 text-base',     // 48px height - preferred for mobile CTAs
  icon: 'h-10 w-10',             // Square icon button
};

// Variant styles
const variants = {
  primary: 'bg-primary text-primary-foreground hover:bg-primary/90',
  secondary: 'bg-secondary text-secondary-foreground hover:bg-secondary/80',
  destructive: 'bg-destructive text-white hover:bg-destructive/90',
  ghost: 'hover:bg-accent hover:text-accent-foreground',
  outline: 'border border-border bg-transparent hover:bg-accent',
  link: 'text-primary underline-offset-4 hover:underline',
};
\`\`\`

**Accessibility:** Buttons with only an icon must have `aria-label`. Loading buttons get `aria-busy="true"` and `disabled`. Never rely on color alone to convey variant meaning.

### Card

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| variant | `'default' \| 'accent' \| 'success' \| 'destructive'` | `'default'` | Border/bg tint |
| padding | `'sm' \| 'md' \| 'lg'` | `'md'` | Internal spacing |
| interactive | `boolean` | `false` | Adds hover/focus states |

\`\`\`typescript
<article className={cn(
  'rounded-lg border bg-card text-card-foreground shadow-sm',
  padding === 'sm' && 'p-3',
  padding === 'md' && 'p-4 md:p-6',
  padding === 'lg' && 'p-6 md:p-8',
  interactive && 'cursor-pointer transition-shadow hover:shadow-md focus-within:ring-2 focus-within:ring-ring',
)}>
  <h3 className="text-lg font-semibold">{title}</h3>
  <p className="mt-2 text-sm text-muted-foreground">{description}</p>
  {children}
</article>
\`\`\`

**Accessibility:** Use `<article>` for self-contained cards. Interactive cards should be wrapped in a link or button for keyboard access. Avoid nesting interactive elements (links inside clickable cards).

### Badge

| Prop | Type | Default |
|------|------|---------|
| variant | `'default' \| 'success' \| 'warning' \| 'destructive' \| 'outline'` | `'default'` |

\`\`\`typescript
const badgeVariants = {
  default: 'bg-primary/10 text-primary',
  success: 'bg-success/10 text-success',
  warning: 'bg-warning/10 text-warning',
  destructive: 'bg-destructive/10 text-destructive',
  outline: 'border border-border text-foreground',
};

<span className={cn('inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium', badgeVariants[variant])}>
  {children}
</span>
\`\`\`

**Accessibility:** If a badge conveys critical status (e.g., "Error"), pair it with `role="status"` or ensure the parent element communicates the meaning to screen readers.

### Input

\`\`\`typescript
<div className="space-y-1.5">
  <label htmlFor="email" className="text-sm font-medium leading-none">
    Email <span className="text-destructive" aria-hidden="true">*</span>
    <span className="sr-only">(required)</span>
  </label>
  <input
    id="email"
    type="email"
    required
    placeholder="you@example.com"
    aria-invalid={!!error}
    aria-describedby={error ? 'email-error' : 'email-hint'}
    className={cn(
      'flex h-10 w-full rounded-md border bg-transparent px-3 py-2 text-sm',
      'placeholder:text-muted-foreground',
      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
      'disabled:cursor-not-allowed disabled:opacity-50',
      error ? 'border-destructive focus-visible:ring-destructive' : 'border-border',
    )}
  />
  {error ? (
    <p id="email-error" className="text-sm text-destructive" role="alert">{error}</p>
  ) : (
    <p id="email-hint" className="text-sm text-muted-foreground">We'll never share your email.</p>
  )}
</div>
\`\`\`

**Accessibility:** Every input needs a visible `<label>` with matching `htmlFor`/`id`. Use `aria-describedby` to link hint or error text. Required fields use the `required` attribute; the asterisk is visual reinforcement only (`aria-hidden="true"`).

### Dialog / Modal

\`\`\`typescript
// Key accessibility requirements for modals:
// 1. Focus trap: Tab cycles within modal, Shift+Tab goes backward
// 2. Escape closes the modal
// 3. Focus returns to the trigger element on close
// 4. Background content gets aria-hidden="true"
// 5. Modal has role="dialog" and aria-labelledby pointing to its title

<div role="dialog" aria-labelledby="dialog-title" aria-modal="true">
  <h2 id="dialog-title" className="text-lg font-semibold">Confirm Action</h2>
  <p className="mt-2 text-sm text-muted-foreground">Are you sure?</p>
  <div className="mt-4 flex justify-end gap-2">
    <button className={variants.secondary} onClick={onClose}>Cancel</button>
    <button className={variants.destructive} onClick={onConfirm}>Delete</button>
  </div>
</div>
\`\`\`

---

## Patterns

### cn() Utility

\`\`\`typescript
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

// Usage patterns:
// Base + conditional
<div className={cn('base-styles', isActive && 'active-styles')}>

// Base + variant + override
<button className={cn(baseStyles, variants[variant], sizes[size], className)}>

// Merging responsive styles (twMerge handles conflicts)
<div className={cn('p-4 md:p-6', className)}> {/* className can override padding */}
\`\`\`

### Form Layout Pattern

\`\`\`typescript
<form onSubmit={handleSubmit} className="space-y-6" noValidate>
  <fieldset className="space-y-4">
    <legend className="text-lg font-semibold">Personal Information</legend>
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      <FormField name="firstName" label="First name" required />
      <FormField name="lastName" label="Last name" required />
    </div>
    <FormField name="email" label="Email" type="email" required />
  </fieldset>

  {/* Form actions - right-aligned, primary action last (tab order) */}
  <div className="flex justify-end gap-3">
    <Button variant="secondary" type="button" onClick={onCancel}>Cancel</Button>
    <Button variant="primary" type="submit" loading={isSubmitting}>Save</Button>
  </div>
</form>
\`\`\`

**Accessibility:** Use `<fieldset>` and `<legend>` for field groups. Place the primary action last in DOM order so keyboard users reach Cancel before Submit. Use `noValidate` on the form to handle validation in JS with proper `aria-invalid` states.

### Empty State Pattern

\`\`\`typescript
<div className="flex flex-col items-center justify-center py-12 text-center" role="status">
  <InboxIcon className="h-12 w-12 text-muted-foreground/50" aria-hidden="true" />
  <h3 className="mt-4 text-lg font-semibold">No messages yet</h3>
  <p className="mt-1 text-sm text-muted-foreground max-w-sm">
    When you receive messages, they'll appear here.
  </p>
  <Button variant="primary" size="sm" className="mt-4">
    Send your first message
  </Button>
</div>
\`\`\`

### Loading State Pattern

\`\`\`typescript
// Skeleton loader for content areas
<div className="animate-pulse space-y-4" aria-busy="true" aria-label="Loading content">
  <div className="h-4 w-3/4 rounded bg-muted" />
  <div className="h-4 w-1/2 rounded bg-muted" />
  <div className="h-32 rounded-lg bg-muted" />
</div>

// Spinner for inline or button loading
<svg className="h-4 w-4 animate-spin" aria-hidden="true" viewBox="0 0 24 24">...</svg>
<span className="sr-only">Loading...</span>
\`\`\`

**Accessibility:** Use `aria-busy="true"` on the container being loaded. Provide an `aria-label` or pair with `sr-only` text so screen readers announce the loading state.

### Responsive Grid Patterns

\`\`\`typescript
// Card grid - 1 col mobile, 2 tablet, 3 desktop
<div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 md:gap-6">

// Sidebar layout - stacked on mobile, side-by-side on desktop
<div className="flex flex-col lg:flex-row gap-6 lg:gap-8">
  <aside className="w-full lg:w-64 lg:shrink-0">...</aside>
  <main className="flex-1 min-w-0">...</main>
</div>

// Two-column form - full width on mobile
<div className="grid grid-cols-1 md:grid-cols-2 gap-4">
\`\`\`

---

## Accessibility (WCAG 2.2 AA)

### Touch Targets

| Element | Minimum Size | Tailwind |
|---------|-------------|----------|
| Buttons, CTAs | 44x44px | `min-h-[44px] min-w-[44px]` |
| Form inputs | 44px height | `h-10` (40px) + padding = 44px |
| Icon buttons | 44x44px | `h-11 w-11` or `p-2.5` on icon |
| Nav links | 44px hit area | `py-2 px-3` with sufficient line-height |

### Focus Management

\`\`\`typescript
// Visible focus ring (keyboard only, not mouse clicks)
className="focus:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"

// Focus within (card containing interactive children)
className="focus-within:ring-2 focus-within:ring-ring"

// Skip-to-content link (first element in body)
<a href="#main-content"
  className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground">
  Skip to content
</a>
\`\`\`

### Contrast Requirements

| Context | Minimum Ratio | Check |
|---------|--------------|-------|
| Normal text (<18px) | 4.5:1 | Body text, labels, inputs |
| Large text (>=18px bold or >=24px) | 3:1 | Headings, large buttons |
| UI components & graphics | 3:1 | Icons, borders, focus rings |
| Placeholder text | 4.5:1 recommended | Input placeholders |

### ARIA Essentials

\`\`\`typescript
// Icon-only button - always needs a label
<button aria-label="Close dialog">
  <XIcon className="h-4 w-4" aria-hidden="true" />
</button>

// Status messages - announced automatically
<div aria-live="polite" aria-atomic="true">
  {successMessage && <p>{successMessage}</p>}
</div>

// Error summary - announced on form submit
<div role="alert" aria-live="assertive">
  <p>Please fix the following errors:</p>
  <ul>{errors.map(e => <li key={e.field}>{e.message}</li>)}</ul>
</div>

// Loading state - communicates to screen readers
<button aria-busy={loading} disabled={loading}>
  {loading ? <Spinner aria-hidden="true" /> : null}
  {loading ? 'Saving...' : 'Save'}
</button>

// Disclosure (accordion/collapsible)
<button aria-expanded={isOpen} aria-controls="panel-1">Section Title</button>
<div id="panel-1" role="region" hidden={!isOpen}>Content</div>
\`\`\`

### Reduced Motion

\`\`\`typescript
// Always respect prefers-reduced-motion
className="transition-transform duration-200 motion-reduce:transition-none motion-reduce:transform-none"

// In Framer Motion
<motion.div
  initial={prefersReducedMotion ? false : { opacity: 0, y: 20 }}
  animate={{ opacity: 1, y: 0 }}
  transition={{ duration: prefersReducedMotion ? 0 : 0.3 }}
/>
\`\`\`

### Screen Reader Utilities

\`\`\`typescript
// Visually hidden but accessible to screen readers
<span className="sr-only">Open navigation menu</span>

// Hide decorative elements from screen readers
<DecorativeIcon aria-hidden="true" />

// Announce dynamic content changes
<div aria-live="polite" className="sr-only">{statusMessage}</div>
\`\`\`
```

## Required Sections

Every DESIGN_SYSTEM.md must include:

1. **TL;DR** - Quick reference with decision trees for colors, buttons, text, spacing
2. **Tokens > Colors** - Core palette + surface colors with HEX, CSS vars, Tailwind, and usage. Dark mode mapping if applicable
3. **Tokens > Typography** - Full type scale with responsive classes, font stack
4. **Tokens > Spacing** - 8pt grid values with common usage patterns
5. **Tokens > Border Radius & Shadows** - Elevation system
6. **Components** - File locations, props tables, code examples for Button, Card, Input, Badge, Dialog at minimum
7. **Patterns** - cn() utility, form layout, empty states, loading states, responsive grids
8. **Accessibility** - Touch targets, focus management, contrast, ARIA patterns, reduced motion, screen reader utilities

## Extraction Guidelines

| What | Where to Find | Fallback |
|------|--------------|----------|
| Colors | `tailwind.config.ts` > `theme.extend.colors`, CSS `--color-*` vars, `globals.css` | Use shadcn defaults |
| Typography | `tailwind.config.ts` > `fontFamily`, font imports in `layout.tsx` or `_app.tsx` | Inter + system stack |
| Spacing | Consistent padding/gap patterns in components | 8pt grid (4px base) |
| Components | Map `components/ui/` structure, identify variant patterns | Document what exists |
| Border Radius | `tailwind.config.ts` > `borderRadius` or component inspection | Tailwind defaults |
| Shadows | `tailwind.config.ts` > `boxShadow` or component inspection | Tailwind defaults |

## Adoption Guidelines

| System | Key Adaptations |
|--------|----------------|
| Material Design 3 | Map MD3 color roles to semantic tokens, use `rounded-2xl`/`rounded-3xl`, 4px grid, dynamic color theming |
| shadcn/ui | Follow component structure, CSS variables for theming, Radix primitives, `cn()` utility |
| Apple HIG | SF Pro fonts, vibrancy effects, iOS-style spacing (compact/regular), large touch targets |
| Ant Design | Enterprise tokens, compact spacing mode, 4px grid, data-dense layouts |

## Usage Guidance

**For agents generating DESIGN_SYSTEM.md:**
- Extract actual values from the codebase -- do not invent tokens that don't exist in the project
- If a section has no project data (e.g., no shadows defined), include the section header with a note like "Not yet defined -- using Tailwind defaults"
- Keep code examples in TypeScript/JSX with Tailwind classes -- this is the expected stack
- Every component example should include at least one accessibility annotation
- The TL;DR section is the most-referenced part; keep it scannable with decision trees, not prose
