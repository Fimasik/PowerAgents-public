# Analytics Events

Event naming conventions, taxonomy, and standard event catalog for consistent, maintainable product analytics.

## Naming Convention

### Format: `object_action`

```
{object}_{action}

Examples:
- sign_up           (user signs up)
- purchase_completed (purchase is completed)
- gift_list_created  (gift list is created)
- wizard_step_completed
```

### Rules

| Rule | Good | Bad | Why |
|------|------|-----|-----|
| snake_case | `user_signed_up` | `userSignedUp`, `user-signed-up` | Universal compatibility |
| Past tense for completed | `purchase_completed` | `purchase_complete` | Clarity of state |
| Object first | `gift_list_created` | `created_gift_list` | Easier to filter/search |
| No internal jargon | `checkout_started` | `pmt_init_v2` | Readable by all stakeholders |
| No generic names | `wizard_step_completed` | `event1`, `track_this` | Self-documenting |
| Consistent verbs | `_completed`, `_started`, `_viewed` | `_done`, `_began`, `_seen` | Predictable patterns |

### Standard Verbs

| Verb | Meaning | Example |
|------|---------|---------|
| `_started` | Process began | `wizard_started`, `checkout_started` |
| `_completed` | Process finished successfully | `purchase_completed`, `job_completed` |
| `_abandoned` | Process stopped before completion | `wizard_abandoned`, `cart_abandoned` |
| `_viewed` | Content displayed | `page_viewed`, `product_viewed` |
| `_clicked` | User interaction | `cta_clicked`, `button_clicked` |
| `_created` | Entity made | `gift_list_created`, `account_created` |
| `_updated` | Entity modified | `profile_updated`, `settings_updated` |
| `_deleted` | Entity removed | `item_deleted`, `list_deleted` |
| `_activated` | Feature first used | `feature_activated`, `trial_activated` |
| `_delivered` | Value provided | `first_value_delivered`, `notification_delivered` |

---

## Event Categories

### Category Prefixes

Group related events by domain:

| Category | Prefix | Examples |
|----------|--------|----------|
| Authentication | `auth_` | `auth_sign_up`, `auth_sign_in`, `auth_password_reset` |
| Onboarding | `onboard_` | `onboard_started`, `onboard_step_completed` |
| Core Job | `job_` | `job_activated`, `job_step_completed` |
| Funnel | `funnel_` | `funnel_step_viewed`, `funnel_converted` |
| Monetization | `purchase_` | `purchase_initiated`, `purchase_completed` |
| Engagement | `engage_` | `engage_session_start`, `engage_feature_used` |
| Error | `error_` | `error_occurred`, `error_recovered` |
| System | `system_` | `system_notification_sent`, `system_email_delivered` |

---

## Standard Event Catalog

### Tier 1: Critical Path (Always Implement)

| Event | Category | Description | Required Parameters |
|-------|----------|-------------|---------------------|
| `sign_up` | Auth | User creates account | `method`, `source` |
| `sign_in` | Auth | User logs in | `method` |
| `first_value_delivered` | Activation | User achieves aha-moment | `value_type`, `time_from_signup` |
| `session_start` | Engagement | New session begins | `session_id`, `is_first_session` |
| `purchase_completed` | Revenue | Transaction successful | `revenue`, `currency`, `product_id` |
| `error_occurred` | Error | Error encountered | `error_type`, `error_code`, `context` |

### Tier 2: Growth Levers (Recommended)

| Event | Category | Description | Required Parameters |
|-------|----------|-------------|---------------------|
| `job_discovered` | Job | User finds a job to do | `job_id`, `discovery_source` |
| `job_activated` | Job | User starts working on job | `job_id`, `time_to_activate` |
| `job_step_completed` | Job | Progress in multi-step job | `job_id`, `step_name`, `step_number` |
| `job_completed` | Job | Job finished successfully | `job_id`, `duration`, `outcome_metric` |
| `job_abandoned` | Job | Job stopped before completion | `job_id`, `last_step`, `abandonment_reason` |
| `feature_activated` | Engagement | Feature first used | `feature_name`, `activation_path` |
| `onboard_completed` | Onboarding | Onboarding flow finished | `duration`, `steps_completed` |

### Tier 3: Diagnostic (Optional)

| Event | Category | Description | Required Parameters |
|-------|----------|-------------|---------------------|
| `page_viewed` | Navigation | Page loaded | `page_name`, `page_path` |
| `cta_clicked` | Engagement | Call-to-action clicked | `cta_id`, `cta_location` |
| `search_performed` | Engagement | Search query submitted | `query`, `results_count` |
| `help_requested` | Support | Help/support accessed | `help_type`, `context` |
| `feedback_submitted` | Engagement | User provided feedback | `feedback_type`, `sentiment` |
| `experiment_exposed` | Testing | User saw A/B variant | `experiment_id`, `variant` |

---

## Parameter Standards

### Required for All Events

```typescript
interface BaseEventParams {
  // Auto-captured
  timestamp: string;      // ISO 8601
  session_id: string;     // Current session
  user_id?: string;       // If authenticated
  device_id: string;      // Anonymous identifier

  // Required
  event_version: string;  // Schema version (e.g., "1.0")
}
```

### Common Parameter Types

| Parameter | Type | Description | Example |
|-----------|------|-------------|---------|
| `source` | enum | Where user came from | `"organic"`, `"paid"`, `"referral"` |
| `method` | enum | How action was performed | `"email"`, `"google"`, `"apple"` |
| `duration` | number | Time in milliseconds | `45000` |
| `revenue` | number | Monetary value (cents) | `1999` |
| `currency` | string | ISO 4217 currency code | `"USD"`, `"EUR"` |
| `step_number` | number | 1-indexed position | `1`, `2`, `3` |
| `context` | object | Additional data | `{ page: "checkout" }` |

### Naming Parameters

| Rule | Good | Bad |
|------|------|-----|
| snake_case | `user_id` | `userId`, `user-id` |
| Descriptive | `abandonment_reason` | `reason`, `r` |
| No abbreviations | `transaction_id` | `txn_id`, `t_id` |
| Consistent types | Always string for IDs | Mixed number/string |

---

## Event Schema Definition

### events-schema.json Format

```json
{
  "version": "1.0",
  "events": {
    "sign_up": {
      "category": "auth",
      "description": "User creates a new account",
      "tier": 1,
      "parameters": {
        "method": {
          "type": "string",
          "required": true,
          "enum": ["email", "google", "apple", "github"],
          "description": "Authentication method used"
        },
        "source": {
          "type": "string",
          "required": false,
          "description": "Attribution source"
        },
        "referral_code": {
          "type": "string",
          "required": false,
          "description": "Referral code if applicable"
        }
      },
      "gtm_event": "sign_up",
      "mixpanel_event": "Sign Up",
      "amplitude_event": "Sign Up"
    }
  }
}
```

### Provider Naming Mapping

Different providers have different conventions:

| Our Event | GTM/GA4 | Mixpanel | Amplitude |
|-----------|---------|----------|-----------|
| `sign_up` | `sign_up` | `Sign Up` | `Sign Up` |
| `purchase_completed` | `purchase` | `Purchase Completed` | `Purchase Completed` |
| `page_viewed` | `page_view` | `Page Viewed` | `Page Viewed` |
| `job_step_completed` | `job_step_completed` | `Job Step Completed` | `Job Step Completed` |

---

## Detail Levels

### Minimal (15-20 events)

For MVPs and early-stage products:

```
auth: sign_up, sign_in
activation: first_value_delivered
engagement: session_start, page_viewed
revenue: purchase_initiated, purchase_completed
error: error_occurred
```

### Medium (30-40 events) — Default

For growth-stage products:

```
auth: sign_up, sign_in, sign_out, password_reset
onboarding: onboard_started, onboard_step_completed, onboard_completed
job: job_discovered, job_activated, job_step_completed, job_completed, job_abandoned
engagement: session_start, page_viewed, feature_activated, cta_clicked
revenue: purchase_initiated, purchase_completed, subscription_started, subscription_cancelled
error: error_occurred, error_recovered
```

### Full (50+ events)

For mature products with dedicated analytics teams:

All medium events plus:
```
search: search_performed, search_result_clicked
social: share_initiated, share_completed, referral_sent
support: help_requested, feedback_submitted, rating_given
experiments: experiment_exposed, experiment_converted
notifications: notification_sent, notification_opened, notification_dismissed
```

---

## Validation Rules

### Pre-Implementation Checklist

For each new event:

- [ ] Name follows `object_action` format
- [ ] Name uses snake_case
- [ ] Category prefix is correct
- [ ] Description is clear and non-technical
- [ ] All required parameters defined
- [ ] Parameter types specified
- [ ] Enums have all valid values
- [ ] Example values provided
- [ ] Tier level assigned (1, 2, or 3)

### Event Audit Questions

| Question | Red Flag |
|----------|----------|
| Can a PM understand this event name? | Internal jargon, abbreviations |
| Does it track outcome or mechanics? | `button_clicked` vs `action_completed` |
| Is it unique or duplicate of another? | `user_signup` and `sign_up` both exist |
| Will we query this in 6 months? | One-off events, debug events |
| Does it have enough context? | Missing required parameters |

---

## Anti-Patterns

### Don't Do This

| Anti-Pattern | Problem | Better Approach |
|--------------|---------|-----------------|
| `click_123` | Meaningless name | `checkout_button_clicked` |
| `trackEvent(name)` | Generic wrapper | Typed event functions |
| `user_did_thing` | Vague | Specific action name |
| `event_v2` | Version in name | Version in parameters |
| `test_event` | Debug left in prod | Remove before deploy |
| `page_view_home_page` | Redundant | `page_viewed` with `page_name: "home"` |

### Common Mistakes

| Mistake | Why It's Bad | Fix |
|---------|--------------|-----|
| Too many events | Analysis paralysis | Start with Tier 1, add as needed |
| Too few parameters | Can't segment | Include context, source, etc. |
| Inconsistent naming | Hard to query | Use this standard |
| No schema | Events drift over time | Maintain events-schema.json |
| No validation | Invalid data in analytics | Runtime parameter validation |

---

## Related Skills

- `analytics-methodology` — AJTBD + Unit Economics framework
- `references/implementation.md` — Technical implementation patterns
- `typescript-patterns` — Type-safe event tracking

## Sources

- [Amplitude Taxonomy Planning](https://amplitude.com/docs/data/data-planning-playbook)
- [Avo Naming Conventions](https://www.avo.app/docs/data-design/best-practices/naming-conventions)
- [Wudpecker Event Naming](https://www.wudpecker.io/blog/simple-event-naming-conventions-for-product-analytics)
