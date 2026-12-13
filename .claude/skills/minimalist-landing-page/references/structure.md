# Landing Page Structure & Implementation

## Core Aesthetic Principles

Every design decision should be intentional and **category-appropriate**. Without direction, generated pages fall back on a few default looks — the ones named in `references/anti-patterns.md` (Purple-to-blue gradients, Inter, cream backgrounds, italic accent words in headlines, numbered "01 / 02 / 03" section labels, monospace eyebrow labels, pill-shaped buttons). Choose against those from the category tokens.

## Three-Part Input Framework (SIMPLIFIED)

With category auto-detection, only Product Surface is required:

| Input | Required? | If Not Provided |
|-------|-----------|-----------------|
| **Product Surface** | YES | Ask user |
| **Context of Use** | Optional | Default: responsive, quick understanding |
| **Constraints/Taste** | Optional | **Auto-detect from category** |

### What You NEED from User
> "What components should the landing page include?"

### What You DON'T NEED (Auto-Detected)
- Color palette → from category tokens
- Typography → from category tokens
- Animation style → from category tokens
- Trust signals → from category tokens

## Typography

### Distinctive Fonts (USE)
- Geist (Vercel's system)
- Space Grotesk
- Manrope
- Cabinet Grotesk
- Satoshi

### AVOID (Overused)
- Inter (except fintech), Roboto, Arial, System fonts as primary

### Type Scale (1.25 Ratio)
```
14px → 16px → 20px → 25px → 31px → 39px → 49px
```

### Typography Rules
- Body text: minimum 16px, line-height 1.5, max-width 65ch
- Headings: tight line-height (1.1-1.2), heavier weight
- Single font family with weight variations for hierarchy

## Color System

### AVOID (AI Slop Indicators)
- Purple-to-blue gradients on white backgrounds
- Timid, evenly-distributed palettes
- Pure black (#000000) for dark mode

### 3-Color Maximum Formula
| Role | Purpose | Example |
|------|---------|---------|
| Neutral base | Dominant, 60-70% | Off-white `#FAFAFA` or dark gray `#0A0A0A` |
| Supporting shade | Structure, 20-30% | `#E5E5E5` or `#1A1A1A` |
| Single accent | CTAs, emphasis, 10% | Brand color (saturated) |

### Dark Mode Rules
- Use `#121212` or `#0A0A0A` — never pure `#000000`
- Desaturate accent colors for dark backgrounds

## Spacing (8px Grid)

```
8px | 16px | 24px | 32px | 48px | 64px | 96px | 128px
```

- Internal spacing <= External spacing (Gestalt proximity)
- Macro whitespace between sections: 64-128px
- Micro whitespace within components: 8-24px

## Mobile-First Architecture

**All landing pages are mobile-first** — base styles are the phone layout and larger screens are added with `min-width` queries (Mobile Review in `references/anti-patterns.md`), because retrofitting a desktop layout onto a phone breaks spacing and touch targets.

### Breakpoint System

| Breakpoint | Tailwind | Use For |
|------------|----------|---------|
| Base (0px) | No prefix | **Mobile phones (default)** |
| 640px | `sm:` | Large phones, small tablets |
| 768px | `md:` | Tablets |
| 1024px | `lg:` | Laptops |
| 1280px | `xl:` | Desktops |

**Always write base styles first, then enhance with `sm:`, `md:`, `lg:`**

### Touch Targets
- Minimum: 44x44px (Apple HIG)
- Minimum spacing between targets: 8px
- Form inputs: minimum 16px font (prevents iOS zoom)

### Mobile-First Patterns

#### Hero Section
```tsx
<section className="
  px-4 py-16 md:px-8 md:py-24 lg:px-16 lg:py-32
">
  <div className="flex flex-col lg:flex-row gap-8 lg:gap-16">
    <div className="flex-1">
      <h1 className="text-3xl md:text-5xl lg:text-6xl font-bold">
        Headline
      </h1>
    </div>
    <div className="flex-1">{/* Visual */}</div>
  </div>
</section>
```

#### CTA Buttons
```tsx
<div className="flex flex-col sm:flex-row gap-4">
  <button className="w-full sm:w-auto min-h-[44px] px-6 py-3">
    Primary CTA
  </button>
  <button className="w-full sm:w-auto min-h-[44px]">
    Secondary CTA
  </button>
</div>
```

#### Navigation
```tsx
<nav className="flex items-center justify-between px-4 py-4">
  <Logo />
  <div className="hidden md:flex gap-8"><NavLinks /></div>
  <button className="md:hidden min-h-[44px] min-w-[44px]"><MenuIcon /></button>
</nav>
```

#### Cards Grid
```tsx
<div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 md:gap-6 lg:gap-8">
  {cards.map(card => <Card key={card.id} {...card} />)}
</div>
```

### Mobile Anti-Patterns (AVOID)

| Anti-Pattern | Fix |
|--------------|-----|
| Hover-only interactions | Use `@media (hover: hover)` |
| Tiny tap targets | Min 44x44px |
| Horizontal scroll | `overflow-x: hidden` on body |
| Desktop-first CSS | Write mobile base styles |
| Large unoptimized images | Use `srcset` + WebP |

## Animation Guidelines

### GPU-Accelerated Only
Only animate: `transform` (translate, scale, rotate), `opacity`

### NEVER Animate
`width`, `height`, `margin`, `padding`, `top/left/right/bottom`. Never use `transition: all`.

### Framer Motion Patterns

```tsx
// Scroll-Triggered
<motion.div
  initial={{ opacity: 0, y: 20 }}
  whileInView={{ opacity: 1, y: 0 }}
  viewport={{ once: true }}
  transition={{ duration: 0.5, ease: "easeOut" }}
/>

// Staggered Children
const container = { hidden: { opacity: 0 }, visible: { opacity: 1, transition: { staggerChildren: 0.1 } } };
const item = { hidden: { opacity: 0, y: 20 }, visible: { opacity: 1, y: 0 } };

// Hover
<motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
  transition={{ type: "spring", stiffness: 400, damping: 17 }} />
```

## Technical Implementation

### React Architecture
- **Server Components** (default) for static content, better SEO
- **Client Components** only for animations (`'use client'` + framer-motion)

### CSS Variables
Use category-specific tokens from `references/design-tokens.md` skill:

```css
:root {
  --background: /* category-specific */;
  --foreground: /* category-specific */;
  --primary: /* category-specific */;
  --accent: /* category-specific */;
}
```

### Tailwind Config
```javascript
module.exports = {
  theme: {
    extend: {
      colors: {
        background: 'hsl(var(--background))',
        foreground: 'hsl(var(--foreground))',
        primary: 'hsl(var(--primary))',
        accent: 'hsl(var(--accent))',
      }
    }
  }
}
```

## Reference Aesthetics

| Company | Signature Elements |
|---------|-------------------|
| **Stripe** | Gradient backgrounds, code-as-design, clean typography |
| **Linear** | Dark mode mastery, subtle gradients with blurs |
| **Vercel** | Generous spacing, low-contrast headlines, Geist font |
| **Notion** | Content-focused, functional minimalism, warm neutrals |

## Quality Checklist

### Typography
- [ ] No generic fonts (Inter, Roboto, Arial)
- [ ] Body text >=16px with 1.5 line-height
- [ ] Max 65ch line width

### Color
- [ ] No purple-blue gradients on white
- [ ] Maximum 3 colors
- [ ] Dark mode uses dark gray, not black
- [ ] WCAG AA contrast (4.5:1)

### Mobile
- [ ] Base styles are mobile styles
- [ ] All `min-width` queries, NO `max-width`
- [ ] Touch targets >=44x44px
- [ ] Full-width CTAs on mobile
- [ ] Mobile nav pattern
- [ ] No horizontal scroll

### Category-Specific
- [ ] Detected category correctly
- [ ] Applied category design tokens
- [ ] Appropriate trust signals
- [ ] Animation style matches category

## Output Format

1. **Detect category** from product description
2. **Report detection**: "Detected [category] → applying [design direction]"
3. Apply design tokens (from `references/design-tokens.md`)
4. Define CSS variables (light + dark)
5. Create Server Components per section
6. Add Client Component wrappers for animations
7. Include responsive breakpoints (mobile-first)
8. Run quality checklist

## Related Skills

- `references/design-tokens.md` — Category-specific CSS variables and typography
- `references/categories.md` — Category detection rules
- `references/anti-patterns.md` — AI slop prevention
- `references/copy-ajtbd.md` — AJTBD-based copywriting
