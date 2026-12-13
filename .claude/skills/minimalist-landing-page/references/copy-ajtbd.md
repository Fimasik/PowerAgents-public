# AJTBD Landing Page Copy Framework

Generate conversion-focused landing page copy based on Advanced Jobs To Be Done methodology. This framework transforms AJTBD segment data into compelling landing page narratives.

---

## Core Principle

> Landing page copy should mirror the user's journey from **Point A** (current struggle) to **Point B** (desired outcome) through the lens of their **Jobs**.

---

## Input Requirements

Before generating copy, you need:

```yaml
segment_data:
  name: "[Segment name]"

  core_jobs:
    - when: "[context/trigger]"
      want: "[expected result]"
      criteria: "[how they judge success]"

  micro_jobs:  # Lower-level tasks within Core Jobs
    - "[Micro Job 1]"
    - "[Micro Job 2]"
    - "[Micro Job 3]"

  big_jobs:
    - want: "[life-level outcome]"
      so_that: "[emotional/strategic goal]"

  triggers:
    - "[What initiates job execution]"

  point_a:  # Current state
    emotions: "[frustration, anxiety, overwhelm, etc.]"
    problems: "[specific problems they face]"

  point_b:  # Desired state
    emotions: "[relief, confidence, joy, etc.]"
    outcomes: "[what success looks like]"

  barriers:  # Objections and anxieties
    - "[Barrier 1: price, complexity, time, etc.]"
    - "[Barrier 2]"

  competitors:  # Current solutions being "hired"
    - "[Competitor/alternative 1]"
    - "[Competitor/alternative 2]"

  product:
    name: "[Product name]"
    features:
      - "[Feature enabling Micro Job 1]"
      - "[Feature enabling Micro Job 2]"
    aha_moments:  # First value experiences
      - "[Quick win 1]"
      - "[Quick win 2]"
```

---

## Landing Page Copy Structure

### Section 1: Hero (Oneliner)

**Formula**: What + Core Job + Value

```markdown
# [Product] helps you [Core Job] [Value/Outcome]

Subheadline: [Core Job] + [Value] + [Key Features that enable it]
```

**Example:**
```markdown
# GiftWise finds the perfect gift in under 2 minutes

Stop guessing. Get AI-powered recommendations based on who they actually are.
```

**Copy Template:**
```markdown
# [Product Name] [verb] [Core Job outcome]

[Expand Core Job] + [primary value] + [how/via what features]
```

---

### Section 2: Micro Jobs Preview

**Purpose**: Show the path to Core Job completion.

```markdown
## How it works

- [Micro Job 1 — action verb + outcome]
- [Micro Job 2 — action verb + outcome]
- [Micro Job 3 — action verb + outcome]
```

**Example:**
```markdown
## How it works

- Tell us about the person — age, interests, relationship
- Get curated recommendations — AI filters thousands of options
- Pick and buy in one click — no more endless searching
```

---

### Section 3: Aha-Moment CTA

**Purpose**: Get user to experience value immediately with the easiest Micro Job.

```markdown
## Try it now

[Embedded interactive element that delivers first Micro Job]

or

[Simple CTA that leads to immediate value]
```

**Example:**
```markdown
## Find a gift in 30 seconds

[Gift finder input: "Who are you shopping for?"]

No signup required. See recommendations instantly.
```

**Aha-Moment Types:**
| Type | Best For | Example |
|------|----------|---------|
| Interactive demo | SaaS, tools | Live product preview |
| Quick quiz | Personalization | "Answer 3 questions" |
| Instant result | AI, search | Show output immediately |
| Free sample | Content, courses | First chapter/lesson |
| Calculator | Finance, ROI | "See your savings" |

---

### Section 4: Value Blocks

**Purpose**: Communicate value for each Core Job / Micro Job.

```markdown
## Why [Product]

### [Value 1 for Core Job 1]
[Benefit statement + how it addresses the job]

### [Value 2 for Core Job 2]
[Benefit statement + how it addresses the job]

### [Value 3 for Micro Job]
[Benefit statement + how it addresses the job]

### [Value 4 for Micro Job]
[Benefit statement + how it addresses the job]
```

**Example:**
```markdown
## Why GiftWise

### Never give a bad gift again
Our AI learns their preferences so every suggestion hits the mark.

### Save hours of searching
No more browsing 47 tabs. Get 5 perfect options in seconds.

### Know it'll arrive on time
Real-time delivery tracking and deadline alerts built in.

### Stay within budget, always
Set your range once. See only gifts you can actually afford.
```

---

### Section 5: Recognition Section ("You Know Yourself")

**Purpose**: User sees themselves in the copy. Validates their struggle.

```markdown
## Sound familiar?

**Do you want [Big Job 1]? Or maybe [Big Job 2]?**

- [Trigger 1]?
- [Trigger 2]?
- [Point A Emotion 1]?
- [Point A Emotion 2]?
- [Point A Problem 1]?
- [Point A Problem 2]?

**You're not alone. And there's a better way.**
```

**Example:**
```markdown
## Sound familiar?

**Want to be the person who always gives thoughtful gifts? Tired of last-minute panic?**

- Birthday coming up and you have no idea what to get?
- Scrolling Amazon for hours with nothing in cart?
- Feeling guilty about giving another gift card?
- Worried they already have everything?
- Dreading the "oh... thanks" fake smile?

**You're not alone. 73% of people feel gift-giving stress. We built GiftWise to fix that.**
```

---

### Section 6: How We Deliver (Core Job Explanation)

**Purpose**: Explain HOW the product executes the Core Job through Micro Jobs.

```markdown
## How [Product] helps you [Core Job]

### [Micro Job 1]
[How we do it] → [Value delivered]

### [Micro Job 2]
[How we do it] → [Value delivered]

### [Micro Job 3]
[How we do it] → [Value delivered]

### [Micro Job 4]
[How we do it] → [Value delivered]
```

**If multiple Core Jobs**, repeat this section for each:

```markdown
## [Core Job 1]: [How we deliver]
[Micro Jobs breakdown]

## [Core Job 2]: [How we deliver]
[Micro Jobs breakdown]
```

**Example:**
```markdown
## How GiftWise finds the perfect gift

### Know their interests instantly
Connect their social profiles or answer quick questions → AI builds a preference profile

### Get smart recommendations
Our algorithm searches 10,000+ products → You see only the top 5 matches

### Compare at a glance
Side-by-side view with reviews and delivery dates → Make confident decisions fast

### Buy without leaving
One-click purchase through trusted retailers → Gift arrives on time, every time
```

---

### Section 7: Point B Loading (Outcome Visualization)

**Purpose**: Paint the picture of success. Load the emotional destination.

```markdown
## Imagine...

### How you'll feel
- [Point B Emotion 1 for Big Job 1]
- [Point B Emotion 2 for Big Job 2]
- [Point B Emotion 3 for Big Job 3]

### What you'll achieve
- [Big Job 1 outcome — visual/concrete]
- [Big Job 2 outcome — visual/concrete]
- [Big Job 3 outcome — visual/concrete]
```

**Example:**
```markdown
## Imagine...

### How you'll feel
- Confident walking into every birthday party
- Relieved knowing you're done shopping in minutes
- Proud when they say "how did you know?!"

### What you'll achieve
- Be known as the thoughtful gift-giver in your circle
- Reclaim hours you used to spend browsing
- Build stronger relationships through meaningful gestures
```

**Visual Enhancement**: This section benefits from imagery showing the outcome state.

---

### Section 8: Barrier Reduction

**Purpose**: Address objections and anxieties head-on.

```markdown
## Common concerns

### [Barrier 1]
[How we address it / Why it's not an issue]

### [Barrier 2]
[How we address it / Why it's not an issue]

### [Barrier 3]
[How we address it / Why it's not an issue]
```

**Common Barriers and Responses:**

| Barrier Type | Response Pattern |
|--------------|------------------|
| Price | Free tier, ROI calculation, money-back guarantee |
| Time | "Takes 2 minutes", instant results, async usage |
| Complexity | "No learning curve", guided setup, templates |
| Trust | Social proof, security badges, testimonials |
| Commitment | No contract, cancel anytime, free trial |
| Privacy | Data policy, no selling data, encryption |

**Example:**
```markdown
## Common concerns

### "What if the suggestions aren't good?"
Our AI improves with feedback. Don't like a suggestion? Tell us why and we'll learn. Plus, every recommendation comes with reviews from real buyers.

### "I don't have time for another app"
GiftWise takes 2 minutes, not 2 hours. Answer a few questions, get your picks, done. Most users finish before their coffee gets cold.

### "What about my data?"
We never sell your data. Your gift preferences stay private. Delete your account anytime and we delete everything.
```

---

### Section 9: Competitor Displacement ("Fire Your Current Solution")

**Purpose**: Help users "fire" their current solution and "hire" yours.

```markdown
## Stop [current painful solution]

### [Competitor/Alternative 1]
[Why it fails them] → [How we're different]

### [Competitor/Alternative 2]
[Why it fails them] → [How we're different]

### [Competitor/Alternative 3]
[Why it fails them] → [How we're different]
```

**Competitor Types:**
- Direct competitors (other products)
- Indirect competitors (manual methods, spreadsheets)
- Non-consumption (doing nothing)

**Example:**
```markdown
## Stop doing gift research the hard way

### Endless Amazon browsing
Hours of scrolling, decision fatigue, generic results → GiftWise shows you 5 perfect options in seconds

### Asking friends for ideas
Awkward conversations, obvious suggestions → Our AI knows preferences they haven't even shared

### Gift cards (again)
Impersonal, says "I didn't try" → Personalized gifts that show you care
```

---

### Section 10: Final CTA

**Purpose**: Clear action with value reinforcement.

```markdown
## [Action verb] + [Core Job] + [Time/Ease qualifier]

[Button: Primary CTA]
[Secondary: Risk reversal or social proof]
```

**Example:**
```markdown
## Find the perfect gift in under 2 minutes

[Get Started Free]

No credit card required. Join 50,000+ thoughtful gift-givers.
```

---

## Complete Copy Template

```markdown
# [Product] helps you [Core Job] [Value]

[Core Job expanded] + [how/features]

---

## How it works

- [Micro Job 1]
- [Micro Job 2]
- [Micro Job 3]

---

## [Aha-Moment CTA]

[Interactive element or simple first action]

---

## Why [Product]

### [Value 1 → Core Job 1]
### [Value 2 → Core Job 2]
### [Value 3 → Micro Job]
### [Value 4 → Micro Job]

---

## Sound familiar?

**[Big Job question]**

- [Trigger]?
- [Trigger]?
- [Point A Emotion]?
- [Point A Problem]?

---

## How [Product] helps you [Core Job]

### [Micro Job 1] → [Value]
### [Micro Job 2] → [Value]
### [Micro Job 3] → [Value]

---

## Imagine...

### How you'll feel
- [Point B Emotion 1]
- [Point B Emotion 2]

### What you'll achieve
- [Big Job 1 outcome]
- [Big Job 2 outcome]

---

## Common concerns

### [Barrier 1]
[Response]

### [Barrier 2]
[Response]

---

## Stop [current solution]

### [Competitor 1]
[Pain] → [Our solution]

### [Competitor 2]
[Pain] → [Our solution]

---

## [Final CTA]

[Button]
[Risk reversal / Social proof]
```

---

## Quality Checklist

Before finalizing copy:

- [ ] **Oneliner** clearly states What + Core Job + Value
- [ ] **Micro Jobs** are actionable and lead to Core Job
- [ ] **Aha-Moment** provides immediate value with low friction
- [ ] **Value blocks** map 1:1 to Core Jobs / Micro Jobs
- [ ] **Recognition section** uses actual triggers and emotions from segment
- [ ] **Point B** is emotionally compelling and visually concrete
- [ ] **Barriers** address real objections (not strawmen)
- [ ] **Competitors** are what users actually use today
- [ ] **No "pain" language** — use AJTBD terms (jobs, triggers, criteria)
- [ ] **All copy is in English**

---

## Integration with Design

When generating full landing page (copy + design):

1. **Copy first**: Generate all sections using this framework
2. **Map to components**: Each section becomes a component
3. **Apply design tokens**: Use category-appropriate styling
4. **Add visuals**: Point B section especially benefits from imagery

| Copy Section | Design Component | Visual Elements |
|--------------|------------------|-----------------|
| Hero | `HeroSection` | Product screenshot, illustration |
| Micro Jobs | `HowItWorks` | Icons, step numbers |
| Aha-Moment | `InteractiveDemo` | Form, widget, calculator |
| Value Blocks | `FeaturesGrid` | Icons, cards |
| Recognition | `SocialProof` | Stats, testimonials |
| How We Deliver | `ProcessSection` | Diagrams, screenshots |
| Point B | `OutcomeSection` | Lifestyle imagery |
| Barriers | `FAQSection` | Accordion, icons |
| Competitors | `ComparisonTable` | Table, before/after |
| Final CTA | `CTASection` | Button, trust badges |

---

## Anti-Patterns

| Don't | Why | Instead |
|-------|-----|---------|
| Generic benefits | Doesn't resonate | Map to specific jobs |
| Feature lists | Users don't care | Show job outcomes |
| Vague outcomes | Not compelling | Concrete Point B imagery |
| Ignored objections | Leaves doubt | Address barriers directly |
| "Pain points" language | Not AJTBD | Use triggers, criteria, jobs |
| Same copy for all segments | Low conversion | Customize per segment |
