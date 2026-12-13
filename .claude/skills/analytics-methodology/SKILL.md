---
name: analytics-methodology
description: Use when setting up or changing product or marketing analytics ("добавь трекинг", "какие события собирать", "set up the pixel"). Event taxonomy, Mixpanel, Amplitude and GTM implementation, ad-platform tracking and attribution, unit economics.
---

# Analytics Methodology

Product analytics framework combining AJTBD methodology (determines WHAT to measure) with Unit Economics Framework (determines HOW to interpret).

## Core Principle

> **Metrics follow jobs, not features.**
>
> Don't track "button_clicked" — track "job_step_completed".
> Don't measure "feature_used" — measure "value_delivered".

## Part 1: AJTBD for Analytics (What to Measure)

### Job-Based Event Design

Traditional analytics tracks features. AJTBD analytics tracks job progress:

| Traditional | AJTBD-Based |
|-------------|-------------|
| `button_clicked` | `job_step_completed` |
| `feature_used` | `value_delivered` |
| `page_viewed` | `job_discovered` |
| `form_submitted` | `job_activated` |
| `purchase_made` | `job_outcome_achieved` |

### Job Lifecycle Events

Every user job follows a lifecycle. Track transitions, not just states:

```
Discovery → Activation → Execution → Success/Failure → Retention
    │           │            │              │              │
    ▼           ▼            ▼              ▼              ▼
job_        job_        job_step_       job_          job_
discovered  activated   completed       completed     repeated
```

### Event Schema Pattern

```typescript
interface JobEvent {
  // Core identifiers
  job_id: string;           // Main job being performed
  job_type: JobType;        // 'frequency' | 'sequential'

  // Progress tracking
  step_name?: string;       // For multi-step jobs
  step_number?: number;     // 1-indexed position
  total_steps?: number;     // Known total if available

  // Outcome measurement
  success_metric?: string;  // What defines success
  success_value?: number;   // Measured outcome

  // Context
  trigger_source: string;   // What initiated this job
  context: Record<string, any>; // Job-specific context
}
```

### Mandatory Events (Tier 1)

These events map directly to job lifecycle stages:

| Event | Job Stage | Parameters | Measures |
|-------|-----------|------------|----------|
| `job_discovered` | Discovery | job_id, discovery_source | Awareness |
| `job_activated` | Activation | job_id, time_to_activate | First value |
| `job_step_completed` | Execution | job_id, step_name, duration | Progress |
| `job_completed` | Success | job_id, outcome_metric | Achievement |
| `job_abandoned` | Failure | job_id, abandonment_reason, last_step | Drop-off |

### Segment by Jobs, Not Demographics

Traditional segmentation groups by who users ARE (age, location, industry).
AJTBD segmentation groups by what users are TRYING TO DO:

| Segment Type | Traditional | AJTBD |
|--------------|-------------|-------|
| Definition | "Users aged 25-34" | "Users trying to X" |
| Cohort | "Premium tier" | "High-frequency job performers" |
| Analysis | "Revenue by country" | "Revenue by job success rate" |

### Four Forces in Analytics

Track the behavioral forces that drive (or block) job completion:

| Force | What to Track | Example Events |
|-------|---------------|----------------|
| **Push** | Pain with current state | `pain_point_encountered`, `workaround_used` |
| **Pull** | Attraction to solution | `feature_discovered`, `benefit_realized` |
| **Anxiety** | Fears about new | `help_requested`, `undo_action` |
| **Habit** | Inertia with old | `legacy_flow_used`, `default_unchanged` |

---

## Part 2: the Unit Economics (How to Interpret)

### The Revenue Equation

Every business metric can be decomposed:

```
Revenue = Users × C1 × C2 × C3 × AvgCheck × Frequency

Where:
- C1: Conversion to registration (visitor → signed up)
- C2: Conversion to activation (signed up → got value)
- C3: Conversion to purchase (activated → paid)
- AvgCheck: Average transaction value
- Frequency: Purchases per time period
```

### Conversion Metrics Mapping

| Metric | Event to Track | Calculation |
|--------|----------------|-------------|
| **C1** (Registration) | `sign_up` | sign_ups / visitors |
| **C2** (Activation) | `first_value_delivered` | activated / sign_ups |
| **C3** (Purchase) | `purchase_completed` | purchasers / activated |
| **AvgCheck** | `purchase_completed.revenue` | sum(revenue) / purchases |
| **Frequency** | `purchase_completed` per user | purchases / unique_purchasers |

### Growth Levers (Priority Order)

the research shows impact order for most products:

| Rank | Lever | Typical Impact | Focus Area |
|------|-------|----------------|------------|
| 1 | **Activation (C2)** | 2-10x | Aha moment, time to value |
| 2 | **Retention** | 1.5-5x | Repeat usage, engagement |
| 3 | **Frequency** | 1.2-3x | Use cases, triggers |
| 4 | **AvgCheck** | 1.1-2x | Upsells, pricing |
| 5 | **C1** | 1.1-1.5x | Onboarding friction |
| 6 | **C3** | 1.05-1.2x | Monetization timing |

### ABCDX Segmentation

Segment users by their value potential:

| Segment | Behavior | Characteristics | Strategy |
|---------|----------|-----------------|----------|
| **A** | Buy fast, buy much | High LTV, low CAC | Scale acquisition |
| **B** | Buy after nurture | Medium LTV, needs onboarding | Improve activation |
| **C** | Buy rarely, little | Low LTV | Automate service |
| **D** | Almost never buy | Very low LTV | Minimize time spent |
| **X** | Not your customer | Zero LTV | Don't acquire |

### ABCDX Events Pattern

```typescript
// Track signals for ABCDX classification
const segmentSignals = {
  A_signals: [
    'purchase_completed_within_24h',
    'premium_plan_selected',
    'multiple_jobs_activated'
  ],
  B_signals: [
    'help_article_viewed',
    'demo_requested',
    'trial_extended'
  ],
  C_signals: [
    'free_tier_only',
    'minimal_engagement',
    'basic_features_only'
  ],
  D_signals: [
    'churned_before_activation',
    'support_heavy',
    'complained_about_price'
  ],
  X_signals: [
    'wrong_use_case',
    'competitor_comparison_only',
    'invalid_business_type'
  ]
};
```

### First Session Design Metrics

The first session determines activation. Track:

| Metric | Definition | Target |
|--------|------------|--------|
| **Time to First Value (TTFV)** | Seconds from sign_up to first_value_delivered | < 300s |
| **Steps to Value** | Actions between sign_up and activation | < 5 steps |
| **First Session Completion** | Users completing onboarding flow | > 60% |
| **Aha Moment Rate** | Users experiencing key insight | > 40% |

---

## Part 3: Combined Framework

### Event Tiers by Business Impact

**Tier 1: Unit Economics (Critical)**

| Event | Maps To | Unit Economics Metric |
|-------|---------|------------------|
| `sign_up` | C1 | Registration conversion |
| `first_value_delivered` | C2 | Activation conversion |
| `purchase_completed` | C3, Revenue | Purchase conversion, AvgCheck |
| `session_start` | Frequency | Engagement rate |

**Tier 2: Job Progress (Growth Levers)**

| Event | Maps To | AJTBD Concept |
|-------|---------|---------------|
| `job_discovered` | Awareness | Job identification |
| `job_step_{N}_completed` | Execution | Job progress |
| `job_completed` | Success | Job outcome |
| `job_abandoned` | Churn risk | Job failure |

**Tier 3: Diagnostic (Understanding)**

| Event | Purpose | Analysis Type |
|-------|---------|---------------|
| `error_occurred` | Friction points | Drop-off diagnosis |
| `feature_activated` | Adoption | Feature usage |
| `segment_identified` | ABCDX | User classification |
| `time_to_value_measured` | TTFV | Activation speed |

### Retention Cohort Analysis

Track job repetition over time:

| Cohort | Definition | Target (Median) | Target (Top 25%) |
|--------|------------|-----------------|------------------|
| Day 1 | Return within 24h | 15% | 30% |
| Day 7 | Return within week | 7% | 15% |
| Day 30 | Return within month | 4% | 10% |

### LTV/CAC Benchmarks

| Metric | Healthy | Warning | Critical |
|--------|---------|---------|----------|
| LTV:CAC | > 3:1 | 2:1 - 3:1 | < 2:1 |
| CAC Payback | < 12 months | 12-18 months | > 18 months |
| Churn (Enterprise) | < 1% | 1-3% | > 3% |
| Churn (SMB) | < 5% | 5-10% | > 10% |

---

## Implementation Checklist

When designing analytics for a new product:

### Phase 1: Define Jobs
- [ ] Identify 3-5 core user jobs (use AJTBD interview data if available)
- [ ] Map job lifecycle stages (discovery → activation → execution → success)
- [ ] Define success metrics for each job

### Phase 2: Map to Unit Economics
- [ ] Define C1, C2, C3 conversion points
- [ ] Identify activation event (first_value_delivered)
- [ ] Set up revenue tracking events

### Phase 3: Create Event Schema
- [ ] Create Tier 1 events (critical path)
- [ ] Add Tier 2 events (job progress)
- [ ] Plan Tier 3 events (diagnostic)

### Phase 4: Configure Dashboards
- [ ] Funnel: sign_up → activation → purchase
- [ ] Retention cohorts: D1, D7, D30
- [ ] Job completion rates by segment

---

## Related Skills

- `references/events.md` — Event naming conventions and taxonomy
- `references/implementation.md` — Technical implementation patterns
- `ajtbd-methodology` — Full AJTBD framework for interviews
- `cognitive-bias-detector` — Avoid analysis biases

## Sources

- [AJTBD Framework](https://ajtbd.com/)
- [Unit Economics Framework](https://heroes.camp/)
- [ABCDX Segmentation](https://zamesin.ru/books/product-howto/abcdx-segmentation/)
- [Amplitude 7% Retention Rule](https://amplitude.com/blog/7-percent-retention-rule)


## Reference Files (progressive disclosure)

MANDATORY ROUTING: before executing a task in this domain, use the Read tool on the matching references/ file below — the hub overview alone is NOT sufficient for execution. Do not preload files the task does not need.

| File | When to read |
|------|--------------|
| `references/events.md` | Event taxonomy, naming conventions, standard event catalog |
| `references/implementation.md` | Provider setup code (Mixpanel/Amplitude/GTM), TypeScript types |
| `references/marketing-analytics.md` | Ad platform tracking, conversion, UTM, ROAS |
| `references/platform-configs.md` | Meta/Google/TikTok pixel configs, CAPI templates |
