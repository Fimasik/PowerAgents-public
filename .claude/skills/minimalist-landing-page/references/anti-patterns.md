# Landing Page Anti-Patterns

Explicit list of patterns to AVOID. AI tends toward distributional convergence — the most common patterns from training data. Break this by actively avoiding these.

## Typography Anti-Patterns

### Fonts to AVOID
| Font | Problem | Use Instead | Exception |
|------|---------|-------------|-----------|
| Inter | Quintessential AI default | Geist, Manrope | OK for Fintech, DevTools (precision contexts) |
| Roboto | Overused, Material default | Space Grotesk | None |
| Arial | Generic system font | Satoshi | None |
| Open Sans | Corporate default | Cabinet Grotesk | None |

**Note**: Inter is acceptable for fintech/devtools where "surgical clarity" matches the trust/precision aesthetic. For all other categories, prefer distinctive alternatives.

### Text Issues
| Anti-Pattern | Fix |
|--------------|-----|
| Body text <16px | Minimum 16px body |
| Line width >80ch | Max 65ch for readability |
| Uniform font weights | Use weight for hierarchy |
| Multiple font families | Single family, vary weights |

## Color Anti-Patterns

### Palettes to AVOID
| Pattern | Problem | Alternative |
|---------|---------|-------------|
| Purple-to-blue gradient on white | #1 AI slop indicator | Bold single color or subtle neutrals |
| Rainbow gradients | Visually noisy | 3-color max |
| Pure black (#000000) dark mode | Doesn't express depth | Dark gray #121212 or #0A0A0A |
| Evenly-distributed colors | No hierarchy | Dominant + accent formula |

### Color Mistakes
| Anti-Pattern | Fix |
|--------------|-----|
| Vivid accents on dark | Desaturate for dark backgrounds |
| Low contrast text | 4.5:1 minimum |
| No clear CTA color | Single accent for CTAs only |

## Layout Anti-Patterns

### Structural Issues
| Anti-Pattern | Better Approach |
|--------------|-----------------|
| Everything centered | Asymmetrical compositions |
| Identical section spacing | Vary 64-96-128px |
| Cramped components | Generous whitespace |
| Decoration over content | Content-first hierarchy |

### Grid Mistakes
| Anti-Pattern | Fix |
|--------------|-----|
| Random spacing values | 8px grid strictly |
| No macro whitespace | 64-128px between sections |
| Internal > external spacing | Gestalt proximity rules |

## Animation Anti-Patterns

### Performance Killers
| NEVER Animate | Safe Alternatives |
|---------------|-------------------|
| `width` | `transform: scaleX()` |
| `height` | `transform: scaleY()` |
| `margin` | `transform: translate()` |
| `padding` | `transform: translate()` |
| `top/left/right/bottom` | `transform: translate()` |

### Timing Issues
| Anti-Pattern | Fix |
|--------------|-----|
| `transition: all` | Specify exact properties |
| Linear easing | Spring physics or easeOut |
| >500ms micro-interactions | 150-300ms |
| Simultaneous everything | Staggered reveals |
| Non-interruptible | Allow user interruption |
| Ignoring reduced-motion | `motion-reduce:` prefix |

## Component Anti-Patterns

### Generic Elements
| Anti-Pattern | Distinctive Alternative |
|--------------|------------------------|
| Default button styles | Custom with brand accent |
| Stock card shadows | Subtle, purposeful elevation |
| Cookie-cutter layouts | Asymmetrical, content-driven |
| Predictable feature grids | Varied card sizes, bento |
| Cream / warm off-white page background | Category neutral base from design tokens |
| Italic accent word inside the headline | Weight or accent color for emphasis |
| Numbered "01 / 02 / 03" section labels | Plain section headings |
| Monospace eyebrow labels above headings | Category body font, or no eyebrow |
| Pill-shaped (`rounded-full`) buttons by default | Radius from the category tokens |

### Technical Mistakes
| Anti-Pattern | Fix |
|--------------|-----|
| All Client Components | Server Components default |
| Default Tailwind colors | Custom design tokens |
| Hardcoded colors in classes | CSS variables |
| Same breakpoints as tutorials | Project-appropriate |

## Mobile Anti-Patterns

### Desktop-First CSS (WRONG)
| Anti-Pattern | Fix |
|--------------|-----|
| `@media (max-width: 768px)` | Use `@media (min-width: 768px)` |
| Base styles = desktop | Base styles = mobile |
| Override for mobile | Enhance for desktop |

```tsx
// WRONG: Desktop-first
className="flex-row max-md:flex-col"

// CORRECT: Mobile-first
className="flex-col md:flex-row"
```

### Touch Target Failures
| Anti-Pattern | Fix |
|--------------|-----|
| Buttons <44px | `min-h-[44px] min-w-[44px]` |
| Links too close | `gap-2` minimum between tappables |
| Hover-only states | Add `:active` and `:focus-visible` |

### Mobile Layout Mistakes
| Anti-Pattern | Fix |
|--------------|-----|
| Fixed widths | `w-full` on mobile, fixed on desktop |
| Side-by-side on mobile | Stack with `flex-col` |
| Tiny mobile padding | `px-4` minimum on mobile |
| Horizontal scroll | `overflow-x-hidden` on body |

### Form Input Zoom
| Anti-Pattern | Fix |
|--------------|-----|
| Input font <16px | `text-base` (16px) minimum |
| Tiny select dropdowns | Full-width on mobile |

### Quick Mobile Fixes
```tsx
// WRONG: Desktop-first button
<button className="px-8 py-2 w-48">

// CORRECT: Mobile-first button
<button className="w-full sm:w-auto min-h-[44px] px-6 py-3">

// WRONG: Fixed layout
<div className="flex gap-8">

// CORRECT: Responsive stacking
<div className="flex flex-col sm:flex-row gap-4 sm:gap-8">

// WRONG: Hover only
<button className="hover:bg-primary">

// CORRECT: Touch-friendly
<button className="hover:bg-primary active:bg-primary/90 focus-visible:ring-2">
```

## Detection Checklist

Run before completing any landing page:

### Quick Scan
- [ ] Search code for `Inter` or `Roboto` — replace if found
- [ ] Search for `bg-blue-500` → `bg-purple-500` gradients — replace
- [ ] Search for `transition: all` or `transition-all` — specify properties
- [ ] Search for `#000000` or `bg-black` in dark mode — use dark gray

### Visual Review
- [ ] Does it look like "every other AI landing page"? — Add distinctiveness
- [ ] Can you identify the aesthetic inspiration? — Should evoke Stripe/Linear/Vercel
- [ ] Is there clear visual hierarchy? — Fix if everything feels equal
- [ ] Do CTAs stand out? — Single accent color should pop

### Technical Review
- [ ] Animation properties GPU-safe? — Only transform/opacity
- [ ] Spacing follows 8px grid? — Check all values
- [ ] Both light/dark themes work? — Test both

### Mobile Review
- [ ] Base styles are mobile? — No prefix = phone styles
- [ ] Only `min-width` queries? — NO `max-width` or `max-md:`
- [ ] Touch targets ≥44px? — Check all buttons/links
- [ ] No horizontal scroll at 375px? — Test in DevTools
- [ ] CTAs full-width on mobile? — `w-full sm:w-auto`
- [ ] Stacked layouts on mobile? — `flex-col md:flex-row`
- [ ] Input fonts ≥16px? — Prevents iOS zoom

## Quick Fixes

When you catch an anti-pattern:

```tsx
// Generic → Distinctive font
-fontFamily: 'Inter, sans-serif'
+fontFamily: 'Geist, system-ui, sans-serif'

// AI gradient → Bold single color
-className="bg-gradient-to-r from-purple-500 to-blue-500"
+className="bg-primary"

// Pure black → Dark gray
-className="dark:bg-black"
+className="dark:bg-[#0A0A0A]"

// Animate all → Specific property
-className="transition-all"
+className="transition-transform"

// Layout shift → Transform only
-<motion.div animate={{ height: 100 }} />
+<motion.div animate={{ scaleY: 1 }} style={{ transformOrigin: 'top' }} />
```
