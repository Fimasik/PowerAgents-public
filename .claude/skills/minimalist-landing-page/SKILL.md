---
name: minimalist-landing-page
description: Use when creating or reviewing a landing page, hero section or marketing site ("сделай лендинг", "проверь hero-секцию", "improve my landing"). Page structure, design tokens by product category, AI-slop anti-patterns, AJTBD segment copy.
---

# Minimalist Landing Page Design System

Hub skill for landing page generation. Loads focused sub-skills and provides the overarching methodology, quality criteria, and decision framework.

## Component Skills

| Skill | Purpose | When to Load |
|-------|---------|--------------|
| `references/structure.md` | Component structure, layout, mobile-first, animation, React architecture, quality checklist | Always for landing pages |
| `references/design-tokens.md` | Category-specific CSS variables, typography, color palettes, animation styles | Always for landing pages |
| `references/categories.md` | Product category detection rules and priority mapping | Always for landing pages |
| `references/anti-patterns.md` | AI slop prevention checklist | Always for landing pages |
| `references/copy-ajtbd.md` | AJTBD-based copywriting for segments | When `--segment` flag used |

## Design Philosophy

### Core Principles

1. **Clarity over cleverness** — Every element must serve a purpose. If removing an element doesn't hurt comprehension, remove it.
2. **Content-first hierarchy** — Typography and spacing do the heavy lifting. Colors accent, they don't dominate.
3. **Performance is design** — A page that loads in 0.5s feels better than a fancy page that loads in 3s. Optimize images, minimize JS.
4. **Mobile-first, desktop-enhanced** — Start with the mobile layout. Desktop adds columns and breathing room, not new content.
5. **Category-aware, not category-locked** — Detection informs defaults, but designer judgment overrides when the product demands it.

### What "Minimalist" Means Here

Minimalist does NOT mean boring, empty, or template-looking. It means:

| Minimalist IS | Minimalist IS NOT |
|--------------|------------------|
| Purposeful whitespace | Random empty space |
| Focused messaging (one CTA per section) | Walls of text with multiple CTAs |
| Subtle, meaningful animation | Static or over-animated |
| System fonts optimized for speed | Five custom fonts loading at once |
| Limited color palette applied consistently | Monochrome gray everything |
| One hero visual that earns its space | Stock photo carousel |

### Inspiration Benchmarks

| Company | What to Learn | Category Relevance |
|---------|---------------|-------------------|
| Stripe | Gradient mesh backgrounds, developer-first copy, code-as-design | devtools, fintech |
| Linear | Dark mode, keyboard-first, snappy animations, concise copy | devtools, b2b-saas |
| Vercel | Performance metrics as design, deploy button CTA, minimal color | devtools |
| Notion | Clean typography, illustration style, feature toggles | b2b-saas, consumer |
| Calm | Breathing animations, soft gradients, serene imagery | wellness |
| Airbnb | Photography-forward, search-centric, trust signals | consumer, ecommerce |

## Generation Workflow

### Full Flow

```
1. Detect category from product description (via references/categories.md)
2. Load design tokens for detected category (via references/design-tokens.md)
3. Determine section order and component structure (via references/structure.md)
4. Generate page with mobile-first responsive layout
5. Run anti-pattern checks (via references/anti-patterns.md)
6. If --segment: inject AJTBD-based copy (via references/copy-ajtbd.md)
7. Final review: performance, accessibility, visual coherence
```

### Decision Tree: Which Sub-Skills to Consult

```
Is this a landing page task?
├── YES → Load ALL of: categories, design-tokens, structure, anti-patterns
│   ├── Is --segment flag used?
│   │   ├── YES → Also load references/copy-ajtbd.md
│   │   └── NO → Use generic copy approach
│   ├── Is there a DESIGN_SYSTEM.md in the project?
│   │   ├── YES → Use project tokens, skip references/design-tokens.md palette
│   │   └── NO → Use references/design-tokens.md category defaults
│   └── Is dark mode requested or category is devtools?
│       ├── YES → Dark mode as default, light as optional
│       └── NO → Light mode as default
└── NO → Don't load this skill
```

## 8 Supported Categories

| Category | Design Direction | Key Signal |
|----------|------------------|------------|
| `fintech` | Trust, precision, security badges | Money, payments, banking |
| `wellness` | Calm, organic, breathing room | Health, meditation, fitness |
| `devtools` | Dark mode, code-as-design | API, SDK, CLI, terminal |
| `consumer` | Playful, vibrant, emotional | App, social, lifestyle |
| `b2b-saas` | Professional, ROI-focused | Team, workflow, business |
| `edtech` | Growth, achievement, progress | Course, learn, training |
| `creative` | Bold, expressive, showcase | Design, portfolio, agency |
| `ecommerce` | Desire, urgency, conversion | Shop, buy, product |

## Quality Criteria

### Must-Have (blocks delivery)

- [ ] Single clear CTA above the fold
- [ ] Mobile-responsive at 320px, 768px, 1024px, 1440px
- [ ] Page weight < 500KB (excluding images)
- [ ] First Contentful Paint < 1.5s
- [ ] All images have alt text
- [ ] Color contrast meets WCAG AA (4.5:1 for text)
- [ ] No horizontal scroll at any breakpoint
- [ ] Touch targets >= 44x44px on mobile

### Should-Have (improve if time permits)

- [ ] Smooth scroll between sections
- [ ] Meaningful hover states on interactive elements
- [ ] Loading state for any dynamic content
- [ ] SEO meta tags (title, description, og:image)
- [ ] Favicon and social share image

### Anti-Pattern Quick Check

Run these checks after generation (detailed list in `references/anti-patterns.md`):

| Check | Symptom | Fix |
|-------|---------|-----|
| AI slop gradient | Rainbow or neon gradients | Limit to 2 colors, subtle angle |
| Generic hero | "Welcome to our platform" | Specific value prop with numbers |
| Icon overload | 12+ feature icons in a grid | Max 4-6 features with descriptions |
| Font soup | 3+ different fonts | Max 2 fonts (heading + body) |
| Empty state | Section with placeholder text | Remove section or write real copy |

## Common Mistakes

### Mistake 1: Category Mismatch

Applying `consumer` playful style to a `fintech` product kills trust. Always run category detection first — don't assume.

### Mistake 2: Desktop-First Layout

Designing a 3-column grid first then cramming it into mobile. Start with single-column mobile, then add columns at breakpoints.

### Mistake 3: Animation Overload

Every section fading/sliding in on scroll. Use animation sparingly — hero entrance + one signature motion per page is enough.

### Mistake 4: Ignoring the Fold

Putting the CTA below 3 sections of features. The hero must contain: headline, subheadline, CTA, and one visual. Everything else is below.

### Mistake 5: Copy-Pasting Inspiration

Cloning Stripe's gradient mesh for an ecommerce product. Inspiration means understanding WHY a design works, not copying WHAT it looks like.

## Integration

| Command | How This Skill Is Used |
|---------|----------------------|
| `/landing-page` | Primary skill — loaded automatically |
| `the frontend-design plugin` | Loaded when target is a landing page |
| `general-purpose` agent | Load this skill in the dispatch prompt |

## Related Skills

- `references/structure.md` — Component architecture and section ordering
- `references/design-tokens.md` — CSS variables and category-specific palettes
- `references/categories.md` — Category detection and design direction mapping
- `references/anti-patterns.md` — AI slop prevention checklist
- `references/copy-ajtbd.md` — AJTBD-based copywriting for segment-targeted pages
- `design-system-knowledge` — General Tailwind CSS and accessibility patterns


## Reference Files (progressive disclosure)

MANDATORY ROUTING: before executing a task in this domain, use the Read tool on the matching references/ file below — the hub overview alone is NOT sufficient for execution. Do not preload files the task does not need.

| File | When to read |
|------|--------------|
| `references/structure.md` | Component structure, section ordering, mobile-first implementation |
| `references/design-tokens.md` | Category-specific CSS variables, typography, palettes, animation |
| `references/categories.md` | Product category detection and design direction mapping |
| `references/anti-patterns.md` | AI-slop prevention checklist |
| `references/copy-ajtbd.md` | Segment-based copywriting (--segment mode) |
