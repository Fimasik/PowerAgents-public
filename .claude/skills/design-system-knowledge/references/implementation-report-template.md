# Design Implementation Template

Standard template for documenting design-to-code implementations.

## Template Structure

```markdown
# Design Implementation: [Component/Page Name]

**Design Source**: [Figma URL or description]
**Implemented By**: Claude Code
**Date**: YYYY-MM-DD
**Status**: Complete | In Progress | Needs Review

---

## Overview

[Brief description of what was implemented and why]

---

## Design Tokens Used

### Colors

| Token | Value | Usage |
|-------|-------|-------|
| Primary | `#3B82F6` / `blue-500` | Buttons, links |
| Secondary | `#6B7280` / `gray-500` | Secondary text |
| Background | `#FFFFFF` / `white` | Page background |
| Surface | `#F9FAFB` / `gray-50` | Cards, sections |
| Error | `#EF4444` / `red-500` | Error states |
| Success | `#10B981` / `green-500` | Success states |

### Typography

| Element | Font | Size | Weight | Line Height |
|---------|------|------|--------|-------------|
| H1 | Inter | 36px / `text-4xl` | 700 | 1.2 |
| H2 | Inter | 30px / `text-3xl` | 600 | 1.3 |
| Body | Inter | 16px / `text-base` | 400 | 1.5 |
| Small | Inter | 14px / `text-sm` | 400 | 1.4 |

### Spacing

| Token | Value | Usage |
|-------|-------|-------|
| xs | 4px / `p-1` | Tight padding |
| sm | 8px / `p-2` | Default gaps |
| md | 16px / `p-4` | Card padding |
| lg | 24px / `p-6` | Section spacing |
| xl | 32px / `p-8` | Page margins |

### Shadows

| Level | Value | Usage |
|-------|-------|-------|
| sm | `shadow-sm` | Subtle elevation |
| md | `shadow-md` | Cards |
| lg | `shadow-lg` | Modals, dropdowns |

---

## Components Created/Modified

### Component 1: [ComponentName]

**Path**: `src/components/[path]/ComponentName.tsx`
**Type**: New | Modified
**Design Reference**: [Section in design file]

#### Props Interface

```typescript
interface ComponentNameProps {
  variant?: 'primary' | 'secondary';
  size?: 'sm' | 'md' | 'lg';
  children: React.ReactNode;
  className?: string;
}
```

#### Usage Example

```tsx
<ComponentName variant="primary" size="md">
  Content here
</ComponentName>
```

#### Responsive Behavior

| Breakpoint | Behavior |
|------------|----------|
| Mobile (default) | [Description, e.g., "Full width, stacked layout"] |
| Tablet (md:) | [Description, e.g., "Side-by-side, 2 columns"] |
| Desktop (lg:) | [Description, e.g., "3 columns, max-width container"] |

#### States

| State | Appearance |
|-------|------------|
| Default | [Description] |
| Hover | [Description, e.g., "Darker background, pointer cursor"] |
| Focus | [Description, e.g., "Blue ring, 2px offset"] |
| Disabled | [Description, e.g., "50% opacity, not-allowed cursor"] |
| Loading | [Description, e.g., "Spinner, disabled interactions"] |

---

### Component 2: [ComponentName]

[Same structure as Component 1]

---

## Accessibility Implementation

### Semantic HTML

```tsx
// Structure used
<main>
  <article>
    <header>
      <h1>Page Title</h1>
    </header>
    <section aria-labelledby="section-title">
      <h2 id="section-title">Section</h2>
    </section>
  </article>
</main>
```

### ARIA Implementation

| Element | ARIA Attributes | Purpose |
|---------|-----------------|---------|
| Modal | `role="dialog"`, `aria-modal="true"` | Dialog semantics |
| Close button | `aria-label="Close"` | Icon button label |
| Form field | `aria-describedby`, `aria-invalid` | Error association |
| Loading | `aria-busy="true"` | Loading state |

### Keyboard Navigation

| Key | Action |
|-----|--------|
| Tab | Move to next focusable element |
| Shift+Tab | Move to previous focusable element |
| Enter | Activate button/link |
| Escape | Close modal/dropdown |
| Arrow keys | Navigate within component |

### Focus Management

- [x] Focus trapped in modals
- [x] Focus returns to trigger on modal close
- [x] Skip links for main content
- [x] Visible focus indicators

### Color Contrast

| Element | Foreground | Background | Ratio | Pass? |
|---------|------------|------------|-------|-------|
| Body text | `gray-900` | `white` | 21:1 | [PASS] |
| Secondary text | `gray-600` | `white` | 6.9:1 | [PASS] |
| Button text | `white` | `blue-600` | 8.6:1 | [PASS] |
| Error text | `red-700` | `white` | 7.5:1 | [PASS] |

---

## Responsive Testing

### Tested Breakpoints

| Breakpoint | Width | Status |
|------------|-------|--------|
| Mobile (xs) | 320px | [PASS] Tested |
| Mobile (sm) | 375px | [PASS] Tested |
| Tablet | 768px | [PASS] Tested |
| Laptop | 1024px | [PASS] Tested |
| Desktop | 1280px | [PASS] Tested |

### Layout Behavior

```
Mobile (< 768px):
┌─────────────────┐
│     Header      │
├─────────────────┤
│     Content     │
│   (full width)  │
├─────────────────┤
│     Footer      │
└─────────────────┘

Desktop (≥ 1024px):
┌─────────────────────────────────┐
│            Header               │
├────────┬────────────────────────┤
│ Sidebar│       Content          │
│        │                        │
├────────┴────────────────────────┤
│            Footer               │
└─────────────────────────────────┘
```

---

## Deviations from Design

| Design Spec | Implementation | Reason |
|-------------|---------------|--------|
| [Original design choice] | [What we implemented] | [Why we deviated] |
| Font: Roboto | Font: Inter | Consistent with existing design system |
| Shadow: custom | Shadow: shadow-md | Using Tailwind defaults for maintainability |

---

## Browser Testing

| Browser | Version | Status | Notes |
|---------|---------|--------|-------|
| Chrome | Latest | [PASS] | - |
| Firefox | Latest | [PASS] | - |
| Safari | Latest | [PASS] | - |
| Edge | Latest | [PASS] | - |
| Mobile Chrome | Latest | [PASS] | - |
| Mobile Safari | Latest | [PASS] | - |

---

## Performance Notes

### Bundle Impact

- New components: ~[X]KB gzipped
- New dependencies: [List or "None"]

### Render Performance

- [x] No layout shifts
- [x] Images optimized
- [x] Lazy loading implemented where appropriate

---

## Files Created/Modified

| File | Action | Description |
|------|--------|-------------|
| `src/components/Button.tsx` | Created | New button component |
| `src/styles/globals.css` | Modified | Added custom utilities |
| `tailwind.config.js` | Modified | Extended color palette |

---

## Testing

- [ ] Unit tests written
- [ ] Storybook stories created
- [ ] Visual regression tests added
- [ ] Accessibility audit passed

---

## Screenshots

### Mobile View
[Screenshot or description]

### Desktop View
[Screenshot or description]

### Interactive States
[Screenshot of hover/focus/active states]

---

## Next Steps

- [ ] [Follow-up task if any]
- [ ] [Documentation to update]
- [ ] [Related components to implement]
```

## Usage Notes

- Always check DESIGN_SYSTEM.md before implementing
- Document ALL deviations from design with reasons
- Test accessibility before marking complete
- Include screenshots for visual documentation
