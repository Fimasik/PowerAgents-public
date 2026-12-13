# Landing Page Aesthetics Reference

Extended reference for creating distinctive, professional landing pages. This guide supplements the `minimalist-landing-page` skill with deeper context and examples.

## Three-Part Framework Deep Dive

Vercel's v0 team identified that effective design prompts need three distinct inputs working together. Without all three, AI defaults to generic patterns.

### 1. Product Surface

**What it is**: Concrete components, features, and data — not abstract descriptions.

| Vague (Bad) | Specific (Good) |
|-------------|-----------------|
| "Build a dashboard" | "Dashboard displaying top 5 performers with names and revenue, deal pipeline with 4 stages, 6-month revenue trend chart" |
| "Create a landing page" | "Hero with headline/subheadline/2 CTAs, features grid with 6 cards each having icon/title/description, pricing with 3 tiers" |
| "Make a form" | "Contact form with name, email, company size dropdown (1-10, 11-50, 51-200, 200+), message textarea, submit button" |

**Key questions:**
- What specific data will be displayed?
- How many items in each list/grid?
- What are the exact fields and options?
- What actions can users take?

### 2. Context of Use

**What it is**: Who's using it, when, why, and on what device.

| Element | Examples |
|---------|----------|
| **Who** | "Sales managers", "first-time visitors", "returning developers" |
| **When** | "During morning standups", "late-night browsing", "while commuting" |
| **Why** | "Quick product understanding in <30 seconds", "detailed comparison shopping" |
| **Device** | "Desktop monitors", "mobile on the go", "tablet in meetings" |

**Impact on design:**
- Mobile-first if primarily mobile usage
- Dense information if power users
- Large touch targets if tablet/mobile
- High contrast if outdoor/variable lighting

### 3. Constraints and Taste

**What it is**: Style direction, platform expectations, aesthetic preferences.

| Vague (Bad) | Specific (Good) |
|-------------|-----------------|
| "Make it look professional" | "Professional but approachable, card-based layout, green for on-track, red for below target" |
| "Make it modern" | "Deep green (#1A4D2E) background with solar yellow (#FFD700) accents, Space Grotesk headings at 48px bold" |
| "Make it clean" | "Linear-style dark mode, subtle gradients, generous whitespace, keyboard navigation hints" |

**Taste indicators:**
- Reference companies (Stripe, Linear, Vercel)
- Specific colors with hex codes
- Typography choices with sizes
- Layout preferences (asymmetrical, card-based)

## Reference Company Aesthetics

### Stripe

**Signature elements:**
- Dynamic gradient backgrounds with smooth color transitions
- Code snippets integrated as both demo and aesthetic element
- Camphor font with varied weights for contrast
- 3D cube animations with DOM elements
- Intersection Observer API for scroll-triggered reveals

**Color approach:**
- Brand gradients (blue-purple-pink)
- Clean white backgrounds with gradient accents
- High contrast text on colored backgrounds

**Animation philosophy:**
- Purposeful, draws attention to key features
- Code snippets that appear to "type themselves"
- Smooth parallax on scroll

**When to use Stripe style:**
- Developer-focused products
- Payment/fintech applications
- Products emphasizing technical reliability

### Linear

**Signature elements:**
- Dark mode mastery — default dark, light secondary
- Inter font with "surgical clarity" and subtle weight shifts
- Linear gradient colors with blurs
- "Orbiter" design system using Radix Primitives
- "Inverted L-shape" global chrome
- Keyboard shortcuts with gentle tooltips

**Color approach:**
- Dark backgrounds (#0A0A0A range)
- Subtle gradient accents (purple-blue)
- Desaturated colors on dark
- Minimal chrome, maximum content

**Animation philosophy:**
- "Soft and timely, flowing like water"
- Subtle hover states
- Smooth transitions between views

**When to use Linear style:**
- Productivity tools
- Developer tools
- Applications emphasizing speed and efficiency

### Vercel

**Signature elements:**
- Geist font system (Geist Sans + Geist Mono)
- Big, low-contrast headlines
- Generous spacing throughout
- Technical elegance
- Documentation as marketing

**Color approach:**
- Black and white foundation
- Minimal accent colors
- High readability priority

**Design principles:**
- Optical alignment (±1px when perception beats geometry)
- Deliberate alignment — every element aligns intentionally
- Tabular numbers for comparisons

**When to use Vercel style:**
- Developer platforms
- Technical products
- Products emphasizing performance/speed

### Notion

**Signature elements:**
- Content-focused design
- Functional minimalism
- Warm neutrals (not cold grays)
- Playful but professional illustrations

**Color approach:**
- Warm background tones
- Accent colors for functionality
- Muted, friendly palette

**When to use Notion style:**
- Productivity tools
- Content platforms
- Products emphasizing flexibility/customization

## Framer Motion Pattern Library

### Page Load Orchestration

```tsx
const pageVariants = {
  initial: { opacity: 0 },
  animate: {
    opacity: 1,
    transition: {
      staggerChildren: 0.15,
      delayChildren: 0.2
    }
  }
};

const sectionVariants = {
  initial: { opacity: 0, y: 30 },
  animate: {
    opacity: 1,
    y: 0,
    transition: {
      duration: 0.6,
      ease: [0.21, 0.47, 0.32, 0.98]
    }
  }
};

export function LandingPage() {
  return (
    <motion.main variants={pageVariants} initial="initial" animate="animate">
      <motion.section variants={sectionVariants}>
        <HeroSection />
      </motion.section>
      <motion.section variants={sectionVariants}>
        <FeaturesSection />
      </motion.section>
      {/* ... */}
    </motion.main>
  );
}
```

### Scroll Progress Indicator

```tsx
'use client';
import { motion, useScroll, useSpring } from 'framer-motion';

export function ScrollProgress() {
  const { scrollYProgress } = useScroll();
  const scaleX = useSpring(scrollYProgress, {
    stiffness: 100,
    damping: 30,
    restDelta: 0.001
  });

  return (
    <motion.div
      className="fixed top-0 left-0 right-0 h-1 bg-primary origin-left z-50"
      style={{ scaleX }}
    />
  );
}
```

### Parallax Section

```tsx
'use client';
import { motion, useScroll, useTransform } from 'framer-motion';
import { useRef } from 'react';

export function ParallaxSection({ children }: { children: React.ReactNode }) {
  const ref = useRef(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"]
  });

  const y = useTransform(scrollYProgress, [0, 1], [100, -100]);

  return (
    <motion.section ref={ref} style={{ y }}>
      {children}
    </motion.section>
  );
}
```

### Card Hover Effect

```tsx
'use client';
import { motion } from 'framer-motion';

export function HoverCard({ children }: { children: React.ReactNode }) {
  return (
    <motion.div
      className="bg-card rounded-lg p-6 border"
      whileHover={{
        scale: 1.02,
        boxShadow: "0 10px 30px rgba(0,0,0,0.1)"
      }}
      transition={{
        type: "spring",
        stiffness: 400,
        damping: 17
      }}
    >
      {children}
    </motion.div>
  );
}
```

### Reduced Motion Support

```tsx
'use client';
import { motion, useReducedMotion } from 'framer-motion';

export function AccessibleAnimation({ children }: { children: React.ReactNode }) {
  const shouldReduceMotion = useReducedMotion();

  return (
    <motion.div
      initial={{ opacity: 0, y: shouldReduceMotion ? 0 : 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{
        duration: shouldReduceMotion ? 0 : 0.5
      }}
    >
      {children}
    </motion.div>
  );
}
```

## Multi-File Skill Structure

For complex design systems, organize skills as directories:

```
minimalist-landing-page/
├── SKILL.md                    # Main entry point (~100 lines)
├── foundations/
│   ├── typography.md          # Font scales, pairing rules
│   ├── colors.md              # Color tokens, palettes
│   └── spacing.md             # Grid system, spacing scale
├── components/
│   ├── hero.md                # Hero section patterns
│   ├── features.md            # Feature grid patterns
│   └── cta.md                 # Call-to-action patterns
└── examples/
    ├── stripe-style.md        # Stripe-inspired example
    └── linear-style.md        # Linear-inspired example
```

**Benefits:**
- Main SKILL.md stays lean (fast loading)
- Sub-files loaded on demand (token efficient)
- Easy to update individual sections
- Clear organization for maintenance

**Reference pattern in SKILL.md:**
```markdown
For typography guidelines, see [foundations/typography.md](foundations/typography.md).
For hero section patterns, see [components/hero.md](components/hero.md).
```

## Usage Examples

### Developer Tools Landing

```bash
/landing-page

# Input:
Product Surface: "Hero with headline + code snippet demo, 3 feature cards with icons,
                  pricing section with 2 tiers (free/pro), GitHub star count badge"
Context: "Developers evaluating CLI tools, desktop primarily, quick scanning"
Taste: "Vercel-style: dark mode, Geist font, generous spacing, code-as-design"
```

### SaaS Product Landing

```bash
/landing-page

# Input:
Product Surface: "Hero with animation, 6 feature bento grid, 3 testimonials with photos,
                  integration logos (Slack, GitHub, Figma), waitlist signup form"
Context: "Startup founders, mobile and desktop, decision makers with limited time"
Taste: "Linear-style: dark mode, subtle gradients, professional but modern"
```

### Content Platform Landing

```bash
/landing-page

# Input:
Product Surface: "Hero with example content preview, feature comparison table,
                  creator testimonials, pricing with 3 tiers, FAQ accordion"
Context: "Content creators, writers, checking on mobile during commute"
Taste: "Notion-style: warm light mode, content-focused, friendly illustrations"
```

## Common Mistakes and Fixes

| Mistake | Fix |
|---------|-----|
| Providing only product surface | Add who uses it and why |
| Vague taste ("make it nice") | Reference specific company or provide hex codes |
| Ignoring device context | Always specify primary device |
| Missing CTA definition | Define exactly what action you want users to take |
| Generic feature descriptions | Specify exact number, icons, content |
