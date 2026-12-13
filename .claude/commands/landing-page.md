---
description: Generate beautiful, distinctive landing pages with context-aware design and AJTBD copy
disable-model-invocation: true
allowed-tools: Agent, Task, Read, Write, Bash, Glob, Grep, Skill, WebSearch, TaskCreate, TaskUpdate, TaskList, TaskGet
argument-hint: [product description] [--segment=X] [--copy-only] [--research] [--dark] [--minimal] [--style=X]
---

# Landing Page Generator

Generate distinctive landing pages with **context-aware design** and **AJTBD-based copy**.

## Core Principles

1. **Mobile-First** — Base styles are mobile. Desktop is enhancement.
2. **Category-Aware** — Auto-detects product type for appropriate design.
3. **Zero Design Knowledge** — Just describe your product.
4. **Segment-Aware Copy** — Generate conversion-focused copy from AJTBD data.

## Pipeline

| Phase | Agent | Output |
|-------|-------|--------|
| 0. Plan | Orchestrator | Generation plan |
| 1. Category Detection | Orchestrator | Product category |
| 2. Copy Generation | general-purpose (with minimalist-landing-page skill) | AJTBD-structured copy (if --segment) |
| 3. Design Token Generation | general-purpose (with minimalist-landing-page skill) | Category-appropriate tokens |
| 4. Component Creation | general-purpose (with minimalist-landing-page skill) | Mobile-first components |
| 5. Quality Verification | general-purpose (with minimalist-landing-page skill) | Anti-pattern check passed |

## Flags

| Flag | Effect |
|------|--------|
| `--segment=X` | Generate AJTBD copy (file path or inline) |
| `--copy-only` | Generate copy without design (requires --segment) |
| `--research` | WebSearch for current trends |
| `--dark` | Generate dark mode as default |
| `--minimal` | Hero + features only |
| `--style=X` | Force specific style (stripe/linear/vercel) |
| `--auto` | No-op: there is no confirmation to skip |

## Category Detection (AUTOMATIC)

| Keywords | Category | Design Direction |
|----------|----------|------------------|
| fintech, payment, banking | `fintech` | Trust, precision, security |
| health, wellness, meditation | `wellness` | Calm, organic, breathing |
| developer, API, SDK | `devtools` | Dark mode, technical |
| app, social, game | `consumer` | Playful, vibrant, emotional |
| B2B, enterprise, SaaS | `b2b-saas` | Professional, ROI-focused |
| education, course | `edtech` | Growth, achievement |
| creative, design | `creative` | Bold, expressive |
| ecommerce, shop | `ecommerce` | Desire, urgency |

If unclear: Default to `b2b-saas`.

## Plan

State the plan in at most 3 lines and proceed. Ask only when a required input is missing, and then ask everything in one message.
The plan names the detected category, so the user can correct it.

## Copy Generation (if --segment flag)

Parse segment from:
- File path: `--segment=product/research/segments/[file].md`
- Segment name: Search project for segment
- Inline: Parse as segment description

Extract AJTBD data:
- Core Jobs, Big Jobs, Micro Jobs
- Triggers, Point A emotions
- Point B outcomes
- Barriers, competitors

Generate copy sections:
- Hero (Oneliner)
- How It Works (Micro Jobs)
- Value Props (per job)
- Recognition ("Sound familiar?")
- How We Deliver
- Point B Loading (emotions/outcomes)
- Barrier Reduction
- Competitor Displacement
- Final CTA

If `--copy-only`: Save copy and stop. No design.

Save copy to:
```
product/marketing/copy/YYYY-MM-DD_[product]_[segment].md
```

## Dispatch to Agent

Send to: `general-purpose`. First instructions inside the dispatch prompt: Glob `**/skills/minimalist-landing-page/SKILL.md` and `**/skills/analytics-methodology/SKILL.md` (project `.claude/` first, then `~/.claude/`, then wherever the plugin installed it) and Read both before generating the page; none found → say so, do not guess. `analytics-methodology` informs the tracking/event-instrumentation guidance the generated page's copy or components reference (if any).

With context:
- Product description
- Category (detected or --style override)
- Segment copy (if generated)
- Flags (dark, minimal, research)

Agent generates:
- Category design tokens
- Mobile-first components
- AJTBD-aware layout (if copy provided)
- Anti-pattern check

## Design Token Generation

Agent applies category-appropriate:
- CSS variables (light + dark)
- Typography
- Color palette
- Trust signals
- Animation style

## Component Creation (MOBILE-FIRST)

- Base styles = mobile (no media query)
- Desktop = enhancement (`sm:`, `md:`, `lg:`)
- Touch targets ≥44px
- Full-width CTAs on mobile
- Stacked layouts → responsive

## Quality Verification

Category-specific checks + universal checks:
- [ ] Mobile-first (base = phone, min-width only)
- [ ] Distinctive fonts (not overused)
- [ ] WCAG AA contrast
- [ ] Category-appropriate design
- [ ] Anti-pattern free

## Save Output

Components + design tokens + documentation.

## Usage Examples

```bash
# Zero-knowledge mode
/landing-page "expense tracking app for small businesses"
→ Detects: fintech + B2B
→ Applies: trust blue, professional

# With AJTBD segment copy
/landing-page "gift app" --segment=product/research/segments/busy-parents.md
→ Reads: segment jobs, forces, barriers
→ Generates: AJTBD copy + design

# Copy only (no design)
/landing-page "meditation app" --segment="stressed professionals" --copy-only
→ Generates: AJTBD copy document
→ Saves: product/marketing/copy/[file].md

# With research
/landing-page --research "fintech budgeting app"
→ Searches: fintech landing trends 2026
→ Applies: fresh patterns

# Force style
/landing-page --style=linear "developer docs"
→ Forces: Linear dark aesthetic
```

## Next Steps

After segment + landing page:
```
/generate-ads --segment=[segment-file]
→ Generate campaigns from same segment
```
