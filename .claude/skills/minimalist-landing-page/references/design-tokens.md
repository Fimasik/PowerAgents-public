# Landing Page Design Tokens

Category-specific design tokens applied based on product category detection (from `references/categories.md` skill).

## Category Design Tokens

### Fintech
```css
:root {
  --background: 0 0% 100%;
  --foreground: 215 25% 12%;
  --primary: 215 100% 50%;      /* Trust blue */
  --accent: 142 70% 45%;        /* Positive green */
  --muted: 215 15% 95%;
}
.dark {
  --background: 220 20% 6%;
  --foreground: 210 20% 98%;
  --primary: 215 90% 60%;
  --accent: 142 60% 50%;
}
```
- **Typography**: Inter or Geist (exception: fintech can use Inter)
- **Signals**: Security badges, encryption icons, regulatory compliance
- **Animation**: Subtle, professional, data-focused
- **Base Hue**: 215 (blue) → analogous for calm trust

### Wellness
```css
:root {
  --background: 45 30% 98%;     /* Warm white */
  --foreground: 150 10% 20%;
  --primary: 150 40% 45%;       /* Calm green */
  --accent: 35 80% 55%;         /* Warm amber */
  --muted: 150 15% 92%;
}
.dark {
  --background: 150 15% 8%;
  --foreground: 45 20% 95%;
  --primary: 150 50% 55%;
  --accent: 35 70% 50%;
}
```
- **Typography**: Lora + Open Sans (warm, organic)
- **Signals**: Credentials, certifications, calming imagery
- **Animation**: Slow, smooth, breathing rhythms
- **Base Hue**: 150 (green) → analogous for serenity

### DevTools
```css
:root {
  --background: 220 15% 97%;
  --foreground: 0 0% 10%;
  --primary: 200 100% 50%;
  --accent: 35 100% 50%;
}
.dark {
  --background: 0 0% 4%;        /* Near black */
  --foreground: 0 0% 95%;
  --primary: 200 100% 60%;      /* Syntax blue */
  --accent: 35 100% 55%;        /* Warning orange */
  --muted: 0 0% 12%;
  --code-bg: 0 0% 8%;
}
```
- **Typography**: JetBrains Mono + Geist (technical)
- **Signals**: GitHub stars, code snippets, CLI examples
- **Animation**: Snappy, keyboard-triggered
- **Default**: Dark mode
- **Base Hue**: 0 (neutral) → complementary accent

### Consumer Apps
```css
:root {
  --background: 0 0% 100%;
  --foreground: 250 20% 15%;
  --primary: 250 90% 60%;       /* Brand purple */
  --accent: 340 90% 60%;        /* Vibrant pink */
  --muted: 250 20% 96%;
}
.dark {
  --background: 250 15% 8%;
  --foreground: 250 10% 98%;
  --primary: 250 80% 70%;
  --accent: 340 80% 65%;
}
```
- **Typography**: Cabinet Grotesk + Satoshi (friendly)
- **Signals**: User counts, app store ratings, social proof
- **Animation**: Bouncy, spring-based, delightful
- **Base Hue**: brand-defined → triadic for energy

### B2B SaaS
```css
:root {
  --background: 0 0% 100%;
  --foreground: 220 15% 15%;
  --primary: 220 90% 50%;       /* Professional blue */
  --accent: 150 70% 45%;        /* Success green */
  --muted: 220 10% 96%;
}
.dark {
  --background: 220 15% 6%;
  --foreground: 220 10% 98%;
  --primary: 220 80% 60%;
  --accent: 150 60% 50%;
}
```
- **Typography**: Geist (hierarchical, clean)
- **Signals**: Enterprise logos, case studies, ROI metrics
- **Animation**: Purposeful, conversion-focused
- **Base Hue**: 220 (blue) → complementary for CTAs

### EdTech
```css
:root {
  --background: 45 20% 98%;     /* Warm white */
  --foreground: 220 15% 15%;
  --primary: 220 80% 50%;       /* Encouraging blue */
  --accent: 45 90% 50%;         /* Achievement gold */
  --success: 142 70% 45%;       /* Progress green */
  --muted: 220 10% 94%;
}
.dark {
  --background: 220 15% 8%;
  --foreground: 45 15% 95%;
  --primary: 220 70% 60%;
  --accent: 45 80% 55%;
  --success: 142 60% 50%;
}
```
- **Typography**: Nunito + Source Sans (approachable, clear)
- **Signals**: Completion rates, institution logos, learner outcomes, certificates
- **Animation**: Celebratory on achievements, progress-indicating
- **Base Hue**: 220 → analogous with warm accent

### Creative/Portfolio
```css
:root {
  --background: 0 0% 100%;
  --foreground: 0 0% 5%;
  --primary: 0 0% 10%;          /* Bold black */
  --accent: 350 90% 55%;        /* Statement red */
  --muted: 0 0% 95%;
}
.dark {
  --background: 0 0% 5%;
  --foreground: 0 0% 98%;
  --primary: 0 0% 98%;
  --accent: 350 80% 60%;
}
```
- **Typography**: Display fonts for impact, clean sans for body
- **Signals**: Portfolio examples, client logos, awards, before/after
- **Animation**: Showcase-style, cursor-following, dramatic reveals

### E-commerce
```css
:root {
  --background: 0 0% 100%;
  --foreground: 0 0% 10%;
  --primary: 220 90% 50%;       /* Trust blue */
  --accent: 15 90% 55%;         /* Urgency orange */
  --sale: 0 85% 50%;            /* Sale red */
  --muted: 220 10% 96%;
}
.dark {
  --background: 220 10% 8%;
  --foreground: 0 0% 98%;
  --primary: 220 80% 60%;
  --accent: 15 80% 60%;
  --sale: 0 75% 55%;
}
```
- **Typography**: Product-focused, scannable pricing, clear hierarchy
- **Signals**: Payment badges, return policy, review counts, "X in cart"
- **Animation**: Hover states for products, cart micro-interactions, urgency timers

## Animation Style by Category

| Category | Style | Duration | Easing |
|----------|-------|----------|--------|
| fintech | Subtle, professional | 200-400ms | ease-out |
| wellness | Slow, smooth | 500-800ms | ease-in-out |
| devtools | Snappy, keyboard-triggered | 100-250ms | ease-out |
| consumer | Bouncy, spring-based | 300-500ms | spring(400, 17) |
| b2b-saas | Purposeful, minimal | 200-400ms | ease-out |
| edtech | Celebratory, progress | 300-600ms | spring(300, 20) |
| creative | Dramatic, showcase | 400-700ms | cubic-bezier |
| ecommerce | Hover-focused, urgency | 150-300ms | ease-out |

## Color Harmony Rules (HSL Manipulation)

```
Complementary: baseHue + 180  (high contrast, energetic)
Analogous:     baseHue +/- 30 (calm, cohesive)
Triadic:       baseHue + 120  (vibrant, balanced)
Split-comp:    baseHue + 150, + 210 (contrast with nuance)
```

## Typography Recommendations by Category

| Category | Primary Font | Secondary Font | Character |
|----------|-------------|----------------|-----------|
| fintech | Inter / Geist | Mono for data | Precise, trustworthy |
| wellness | Lora | Open Sans | Warm, organic |
| devtools | JetBrains Mono | Geist | Technical, sharp |
| consumer | Cabinet Grotesk | Satoshi | Friendly, approachable |
| b2b-saas | Geist | System stack | Clean, hierarchical |
| edtech | Nunito | Source Sans | Approachable, clear |
| creative | Display font (varies) | Clean sans | Bold, expressive |
| ecommerce | System-optimized | Mono for prices | Scannable, fast |

## CSS Variables Structure

All categories follow this pattern:

```css
:root {
  --background: /* category-specific */;
  --foreground: /* category-specific */;
  --primary: /* category-specific */;
  --accent: /* category-specific */;
  --muted: /* category-specific */;
  --primary-foreground: 0 0% 98%;
  --muted-foreground: 0 0% 45.1%;
  --border: 0 0% 89.8%;
  --radius: 0.5rem;
}

.dark {
  /* Dark mode values from category tokens */
}
```

**Important**: Copy the actual HSL values from the detected category — do not use generic neutral values.

## Related Skills

- `references/categories.md` — Category detection rules
- `references/structure.md` — Component structure and layout patterns
- `references/anti-patterns.md` — AI slop prevention
- `references/copy-ajtbd.md` — AJTBD-based copywriting
