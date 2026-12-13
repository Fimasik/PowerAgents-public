# Landing Page Categories

Auto-detect product category from description keywords to apply the right design direction. This skill bridges detection logic and the `references/design-tokens.md` skill — it tells you which category to pick and exactly what that choice means for typography, color, animation, trust signals, and layout.

## Category Detection Table

Scan the product description (name, tagline, feature list) for these keywords. Match is case-insensitive. A single strong keyword is enough; two or more weak keywords confirm.

| Keywords (strong in **bold**) | Category | Design Direction |
|-------------------------------|----------|------------------|
| **fintech**, **payment**, **banking**, money, invest, crypto, wallet, expense, lending, insurance, neobank, trading | `fintech` | Trust, precision, security badges |
| **health**, **wellness**, **meditation**, fitness, therapy, yoga, mental, mindfulness, sleep, nutrition, wellbeing, self-care | `wellness` | Calm, organic, breathing room |
| **developer**, **API**, **SDK**, **CLI**, code, terminal, devops, infrastructure, open-source, framework, library, git, CI/CD, backend | `devtools` | Dark mode, code-as-design |
| **app**, social, game, consumer, lifestyle, gift, personal, photo, dating, music, entertainment, streaming | `consumer` | Playful, vibrant, emotional |
| **B2B**, **enterprise**, **SaaS**, business, team, workflow, productivity, CRM, ERP, dashboard, collaboration, pipeline | `b2b-saas` | Professional, ROI-focused |
| **education**, **course**, **learn**, student, teacher, training, academy, LMS, tutoring, curriculum, certification | `edtech` | Growth, achievement, progress |
| **creative**, **design**, **portfolio**, agency, art, studio, photography, illustration, branding, freelance | `creative` | Bold, expressive, showcase |
| **ecommerce**, **shop**, **store**, product, marketplace, retail, buy, cart, checkout, subscription-box, DTC | `ecommerce` | Desire, urgency, conversion |

### Detection Heuristics

These rules help resolve ambiguous descriptions where simple keyword matching falls short.

1. **Audience signal override** — If the description explicitly names the audience ("for developers", "for small businesses"), that audience determines category regardless of product keywords. A meditation app "for developers" is `devtools`, not `wellness`.

2. **Revenue model signal** — Pricing language reveals category intent:
   - "per seat", "per user/month", "enterprise plan" → `b2b-saas`
   - "free to download", "in-app purchases" → `consumer`
   - "add to cart", "shipping", "returns" → `ecommerce`
   - "enroll", "tuition", "certificate" → `edtech`

3. **Technical depth signal** — If the description includes code snippets, CLI commands, API endpoints, or mentions documentation, treat as `devtools` even if the product serves another domain (e.g., a payments API is `devtools`, not `fintech`).

4. **Verb-based clues** — The primary action verb hints at category:
   - "track", "manage", "automate" → `b2b-saas`
   - "create", "design", "build" → `creative`
   - "buy", "order", "browse" → `ecommerce`
   - "learn", "study", "practice" → `edtech`
   - "relax", "breathe", "heal" → `wellness`

5. **When nothing matches** — Default to `b2b-saas`. It produces the safest, most professional result and avoids jarring mismatches.

## Multi-Category Priority Rules

Products often match multiple categories. Use this ranked priority system to pick the primary.

| Priority | Rule | Rationale | Example |
|----------|------|-----------|---------|
| 1 | **Domain-specific** beats generic | Specialized domains have stricter user expectations | fintech > consumer |
| 2 | **Trust-critical** beats aesthetic | Users won't engage with finance/health if design feels casual | fintech > wellness |
| 3 | **Technical audience** beats playful | Developers judge credibility by precision, not whimsy | devtools > consumer |
| 4 | **B2B context** beats B2C | Enterprise buyers expect professional framing | b2b-saas > consumer |
| 5 | **Primary purpose** beats secondary feature | The core value prop defines the category | edtech > ecommerce (course platform with merch store) |

### Priority Tiebreaker

If two categories share the same priority tier, pick the one whose keywords appear more frequently in the description. If still tied, pick the one that appears earliest (headline > subheadline > body).

### Resolution Examples

| Description | Matches | Winner | Why |
|-------------|---------|--------|-----|
| "Fintech wellness app" | fintech, wellness | **fintech** | Trust-critical (rule 2) |
| "Developer game engine" | devtools, consumer | **devtools** | Technical audience (rule 3) |
| "B2B ecommerce platform" | b2b-saas, ecommerce | **b2b-saas** | B2B context (rule 4) |
| "Educational game for kids" | edtech, consumer | **edtech** | Primary purpose (rule 5) |
| "Portfolio for photographers" | creative, consumer | **creative** | Domain-specific (rule 1) |
| "Open-source payments SDK" | devtools, fintech | **devtools** | Technical audience — it's an SDK (rule 3 + heuristic 3) |
| "Meditation app" | wellness, consumer | **wellness** | Domain-specific (rule 1) |
| "Team productivity dashboard" | b2b-saas | **b2b-saas** | Single match, no conflict |

## Hybrid Approach

After picking the primary category, check if a secondary category adds value. Apply primary category tokens fully, then borrow specific accent elements from the secondary. This prevents bland single-category designs while keeping visual coherence.

### What to Borrow from Secondary

| Element | Borrow? | How |
|---------|---------|-----|
| Color palette | No | Always use primary's palette — mixing palettes creates visual noise |
| Typography | No | Stick with primary's font pairing |
| Animation timing | Selectively | Blend durations (e.g., primary 200ms + secondary 500ms → use 350ms) |
| Trust signals | Yes | Add secondary's trust signals alongside primary's |
| Spacing rhythm | Selectively | Use secondary's spacing if it creates better breathing room |
| Section patterns | Yes | Borrow section types (e.g., code block from devtools, progress bar from edtech) |

### Hybrid Combinations

| Primary + Secondary | What Changes | Concrete Token Adjustments |
|---------------------|-------------|---------------------------|
| Fintech + Wellness | Trust blues with calm spacing | Keep fintech palette; increase section spacing to 96-128px; slow animation to 300-500ms |
| DevTools + Consumer | Dark mode with playful accents | Keep devtools dark palette; use spring easing instead of ease-out; add bouncy hover states |
| EdTech + Consumer | Achievement with vibrant engagement | Keep edtech palette; add spring animations (stiffness: 400); borrow app-store social proof |
| B2B + Creative | Professional with bold accents | Keep b2b-saas palette; use display font for hero heading only; add portfolio-style case study section |
| Ecommerce + Fintech | Conversion with trust emphasis | Keep ecommerce palette; add security badges near checkout CTA; use fintech's subtle animation timing |
| Wellness + EdTech | Calm with progress indicators | Keep wellness palette; add progress bars and achievement markers; keep slow animation |
| Creative + Ecommerce | Showcase with conversion focus | Keep creative palette; add pricing cards and urgency elements; keep dramatic reveal animations |
| DevTools + B2B | Technical with enterprise framing | Keep devtools dark palette; add enterprise logos and ROI metrics; keep snappy animations |

## Category-to-Design-Token Mapping

Each category maps to specific design tokens from the `references/design-tokens.md` skill. This table is the bridge — use it to know exactly which tokens to apply after detection.

### Color Tokens

| Category | Primary (HSL) | Accent (HSL) | Base Hue | Harmony | Dark Mode Default? |
|----------|--------------|-------------|----------|---------|-------------------|
| `fintech` | `215 100% 50%` (trust blue) | `142 70% 45%` (positive green) | 215 | Analogous | No |
| `wellness` | `150 40% 45%` (calm green) | `35 80% 55%` (warm amber) | 150 | Analogous | No |
| `devtools` | `200 100% 50%` (syntax blue) | `35 100% 50%` (warning orange) | 0 (neutral) | Complementary | **Yes** |
| `consumer` | `250 90% 60%` (brand purple) | `340 90% 60%` (vibrant pink) | Brand-defined | Triadic | No |
| `b2b-saas` | `220 90% 50%` (professional blue) | `150 70% 45%` (success green) | 220 | Complementary | No |
| `edtech` | `220 80% 50%` (encouraging blue) | `45 90% 50%` (achievement gold) | 220 | Analogous + warm | No |
| `creative` | `0 0% 10%` (bold black) | `350 90% 55%` (statement red) | N/A | High contrast | No |
| `ecommerce` | `220 90% 50%` (trust blue) | `15 90% 55%` (urgency orange) | 220 | Complementary | No |

### Typography Tokens

| Category | Primary Font | Secondary Font | Font Character | Heading Weight | Body Size |
|----------|-------------|----------------|---------------|---------------|-----------|
| `fintech` | Inter or Geist | Mono for data displays | Precise, trustworthy | 600-700 | 16px |
| `wellness` | Lora | Open Sans | Warm, organic, inviting | 500-600 | 17-18px (more breathing room) |
| `devtools` | JetBrains Mono | Geist | Technical, sharp, no-nonsense | 600-700 | 15-16px (code-dense) |
| `consumer` | Cabinet Grotesk | Satoshi | Friendly, approachable | 700-800 | 16-17px |
| `b2b-saas` | Geist | System stack | Clean, hierarchical, scannable | 600-700 | 16px |
| `edtech` | Nunito | Source Sans | Approachable, clear, encouraging | 600-700 | 16-17px |
| `creative` | Display font (varies) | Clean sans (Satoshi/Geist) | Bold, expressive, unique | 700-900 | 16-18px |
| `ecommerce` | System-optimized | Mono for prices | Scannable, fast-loading | 600-700 | 16px |

### Animation Tokens

| Category | Style | Duration Range | Easing | Signature Motion |
|----------|-------|---------------|--------|-----------------|
| `fintech` | Subtle, professional | 200-400ms | `ease-out` | Smooth data transitions, counter animations |
| `wellness` | Slow, smooth | 500-800ms | `ease-in-out` | Breathing rhythm, parallax float |
| `devtools` | Snappy, keyboard-triggered | 100-250ms | `ease-out` | Terminal typing, syntax highlight cascade |
| `consumer` | Bouncy, spring-based | 300-500ms | `spring(400, 17)` | Playful hover wobble, confetti bursts |
| `b2b-saas` | Purposeful, minimal | 200-400ms | `ease-out` | Fade-up on scroll, chart draw-in |
| `edtech` | Celebratory, progress | 300-600ms | `spring(300, 20)` | Progress bar fill, achievement unlock |
| `creative` | Dramatic, showcase | 400-700ms | `cubic-bezier` | Parallax reveal, cursor-follow, gallery transitions |
| `ecommerce` | Hover-focused, urgency | 150-300ms | `ease-out` | Product zoom, cart bounce, countdown tick |

### Trust Signals by Category

| Category | Primary Signals | Secondary Signals | Placement |
|----------|----------------|-------------------|-----------|
| `fintech` | Security badges, encryption icons, regulatory compliance (SOC2, PCI) | Partner bank logos, transaction volume | Near CTAs and data entry |
| `wellness` | Practitioner credentials, clinical certifications, research citations | User testimonials, before/after | Above fold and testimonial section |
| `devtools` | GitHub stars, npm downloads, code snippets, CLI examples | Contributor count, company adopters | Hero section and integration section |
| `consumer` | App store ratings, user counts, social media mentions | Press logos, influencer quotes | Social proof bar below hero |
| `b2b-saas` | Enterprise client logos, case studies with metrics, ROI calculators | G2/Capterra ratings, compliance badges | Logo bar + dedicated case study section |
| `edtech` | Completion rates, institution partnerships, learner outcomes | Certificate previews, instructor credentials | Stats section + testimonials |
| `creative` | Portfolio examples, client logos, awards won | Before/after comparisons, process showcase | Gallery section + client grid |
| `ecommerce` | Payment method badges, return policy, star ratings, review counts | "X people viewing", "Y sold today" | Product cards + checkout area |

## Per-Category Design Direction

Detailed guidance for each category beyond just tokens — how the overall page should feel.

### Fintech
- **Visual tone**: Clean, precise, institutional. Think Bloomberg terminal meets modern web.
- **Hero pattern**: Headline with a key metric or security promise. Dashboard preview or card mockup as visual.
- **Section flow**: Hero → Trust bar (compliance logos) → Features (with data viz) → Security section → Pricing → CTA.
- **Avoid**: Playful illustrations, rounded corners >8px, casual language, crypto-bro aesthetics.

### Wellness
- **Visual tone**: Serene, organic, unhurried. Generous whitespace is a feature, not wasted space.
- **Hero pattern**: Aspirational headline with nature/calm imagery. Soft gradients (not linear — radial or mesh).
- **Section flow**: Hero → Benefits (emotional) → How it works → Practitioner credentials → Testimonials → CTA.
- **Avoid**: Aggressive CTAs, urgency language, dense feature grids, sharp geometric shapes.

### DevTools
- **Visual tone**: Dark, technical, efficient. Code is content — show it proudly.
- **Hero pattern**: One-liner value prop + terminal/code block showing installation or usage. Ship dark mode by default.
- **Section flow**: Hero (with code) → Install command → Feature highlights (with code examples) → Integration logos → Pricing → Docs link.
- **Avoid**: Marketing fluff, stock photos, light mode as default, hiding the API behind "book a demo".

### Consumer
- **Visual tone**: Vibrant, emotional, social. The design should make people smile.
- **Hero pattern**: Bold headline with product screenshot or device mockup. Animated or interactive element.
- **Section flow**: Hero → Social proof bar → App preview/features → User stories → Download CTA.
- **Avoid**: Corporate language, muted palettes, dense text blocks, enterprise-style feature tables.

### B2B SaaS
- **Visual tone**: Professional, structured, ROI-focused. Every element should support the business case.
- **Hero pattern**: Clear value prop + product screenshot. "Used by" logo bar directly below.
- **Section flow**: Hero → Logo bar → Feature grid (with metrics) → Case study → Pricing → Enterprise CTA.
- **Avoid**: Playful illustrations that undermine credibility, vague claims without numbers, consumer-style app store badges.

### EdTech
- **Visual tone**: Encouraging, warm, progress-oriented. Design should feel like an achievement.
- **Hero pattern**: Aspirational headline about outcomes (not features). Student/learner imagery or course preview.
- **Section flow**: Hero → Outcome stats → Course/content preview → Instructor credentials → Testimonials → Enrollment CTA.
- **Avoid**: Overwhelming course catalogs on landing page, cold corporate tone, gaming aesthetics (unless gamified learning product).

### Creative
- **Visual tone**: Bold, expressive, portfolio-quality. The landing page IS the portfolio — it must demonstrate creative skill.
- **Hero pattern**: Dramatic visual (full-bleed image or video). Minimal text — let work speak.
- **Section flow**: Hero (visual impact) → Selected work gallery → Services/approach → Client logos → Contact CTA.
- **Avoid**: Stock photography, template-feeling layouts, text-heavy sections, conventional grid layouts.

### Ecommerce
- **Visual tone**: Product-focused, scannable, conversion-optimized. Every pixel should reduce friction to purchase.
- **Hero pattern**: Hero product with pricing and primary CTA above fold. Limited-time offer if applicable.
- **Section flow**: Hero (product + CTA) → Social proof → Product details/gallery → Reviews → Cross-sells → Purchase CTA.
- **Avoid**: Long narratives before showing products, hiding prices, complex navigation on landing pages, slow-loading images.

## Usage

1. Parse product description (name, tagline, feature list, audience)
2. Match keywords against detection table (strong keywords first)
3. Apply detection heuristics for ambiguous cases
4. If multiple matches, apply priority rules with tiebreaker
5. Report: "Detected **[category]** → applying [design direction]"
6. If secondary category adds value, note: "Hybrid: borrowing [elements] from [secondary]"
7. Load corresponding design tokens from `references/design-tokens.md`
8. Follow per-category design direction guidance for layout and tone

## Related Skills

- `references/design-tokens.md` — Full CSS variable definitions per category (the tokens this skill maps to)
- `references/structure.md` — Component structure, mobile-first patterns, React architecture
- `references/anti-patterns.md` — AI slop prevention checklist
- `references/copy-ajtbd.md` — AJTBD-based copywriting for segment-targeted pages
