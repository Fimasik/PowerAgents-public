# Marketing Analytics

Tracking setup for ad platforms: pixels, conversions, attribution, ROAS.

## Ad Platforms

### Supported Platforms

| Platform | Pixel/Tag | Conversions API | Standard Events |
|----------|-----------|-----------------|-----------------|
| **Meta (Facebook/Instagram)** | Meta Pixel | Conversions API (CAPI) | 17 standard |
| **Google Ads** | gtag.js | Enhanced Conversions | 10+ standard |
| **TikTok** | TikTok Pixel | Events API | 14 standard |
| **LinkedIn** | Insight Tag | Conversions API | 6 standard |
| **Twitter/X** | Twitter Pixel | — | 5 standard |

### Implementation Priority

```
1. Meta Pixel + CAPI     → 60-70% of ad budget is typically here
2. Google Ads gtag       → Search + Display + YouTube
3. TikTok Pixel          → If target audience < 35 years old
4. LinkedIn              → B2B products
```

---

## Standard Events by Platform

### Meta (Facebook) Standard Events

| Event | When to Fire | Parameters |
|-------|-------------|------------|
| `PageView` | Every page | — |
| `ViewContent` | Product/content view | content_ids, content_type, value |
| `Search` | Site search | search_string, content_ids |
| `AddToCart` | Add to cart | content_ids, content_type, value, currency |
| `AddToWishlist` | Add to wishlist | content_ids, content_type, value |
| `InitiateCheckout` | Begin checkout | content_ids, value, currency, num_items |
| `AddPaymentInfo` | Enter payment details | content_ids, value, currency |
| `Purchase` | Purchase | content_ids, value, currency, content_type |
| `Lead` | Lead (application, signup) | value, currency |
| `CompleteRegistration` | Registration complete | value, currency, status |
| `Subscribe` | Subscription | value, currency, predicted_ltv |
| `StartTrial` | Trial started | value, currency, predicted_ltv |

### Google Ads Conversion Events

| Event | When to Fire | Parameters |
|-------|-------------|------------|
| `conversion` | Target action | send_to, value, currency, transaction_id |
| `page_view` | Page view | page_title, page_location |
| `purchase` | Purchase | transaction_id, value, currency, items |
| `sign_up` | Registration | method |
| `generate_lead` | Lead generation | value, currency |
| `begin_checkout` | Begin checkout | value, currency, items |
| `add_to_cart` | Add to cart | value, currency, items |

### TikTok Standard Events

| Event | When to Fire |
|-------|-------------|
| `ViewContent` | Content view |
| `ClickButton` | CTA click |
| `Search` | Search |
| `AddToWishlist` | Add to wishlist |
| `AddToCart` | Add to cart |
| `InitiateCheckout` | Begin checkout |
| `AddPaymentInfo` | Enter payment |
| `CompletePayment` | Payment complete |
| `PlaceAnOrder` | Order placed |
| `Contact` | Contact |
| `SubmitForm` | Form submission |
| `Subscribe` | Subscription |
| `CompleteRegistration` | Registration |

---

## Tracking Architecture

### Client-Side + Server-Side

```
Browser                          Server                         Ad Platform
───────                          ──────                         ───────────

User Action ──→ Pixel fires ─────────────────────────────────→  Pixel Event
     │                                                          (deduplicated)
     └────────→ API call ──→ Server receives ──→ CAPI/API ───→  Server Event
                             + enriches data
```

### Why Server-Side (CAPI) is Needed

| Client-Side Problem | Server-Side Solution |
|---------------------|---------------------|
| Ad blockers (~30% of users) | Bypasses blockers |
| iOS 14.5+ ATT (~70% opt-out) | Improves match rate |
| Cookie deprecation | First-party data |
| Data loss during navigation | Reliable delivery |

### Event Matching (Deduplication)

To avoid double counting, use `event_id`:

```typescript
const eventId = generateEventId(); // UUID v4

// Client-side
fbq('track', 'Purchase', params, { eventID: eventId });

// Server-side (CAPI)
await sendToCAPI({
  event_name: 'Purchase',
  event_id: eventId,  // Same ID
  ...params
});
```

---

## UTM Attribution

### Parameters

| Parameter | Purpose | Example |
|-----------|---------|---------|
| `utm_source` | Traffic source | facebook, google, newsletter |
| `utm_medium` | Channel | cpc, email, social, organic |
| `utm_campaign` | Campaign name | summer_sale_2024 |
| `utm_term` | Keyword (for search) | running+shoes |
| `utm_content` | Creative variant | video_v2, banner_blue |

### First-Touch vs Last-Touch

| Model | When to Use |
|-------|------------|
| **First-Touch** | For awareness campaigns, top of funnel |
| **Last-Touch** | For performance campaigns, bottom of funnel |
| **Linear** | For long sales cycles |

### First-Touch Implementation

```typescript
// Store first touch for 30 days
const UTM_STORAGE_KEY = 'first_touch_utm';
const UTM_EXPIRY_DAYS = 30;

function captureFirstTouchUTM(): void {
  if (localStorage.getItem(UTM_STORAGE_KEY)) return; // Already exists

  const params = new URLSearchParams(window.location.search);
  const utm = {
    source: params.get('utm_source'),
    medium: params.get('utm_medium'),
    campaign: params.get('utm_campaign'),
    term: params.get('utm_term'),
    content: params.get('utm_content'),
    landing_page: window.location.pathname,
    captured_at: new Date().toISOString(),
  };

  if (utm.source) {
    localStorage.setItem(UTM_STORAGE_KEY, JSON.stringify(utm));
  }
}
```

---

## Consent Management

### GDPR / ePrivacy Requirements

| Cookie Type | Requires Consent | Examples |
|-------------|-----------------|----------|
| Strictly Necessary | No | Session, cart |
| Analytics | Yes | GA4, Mixpanel |
| Marketing | Yes | Meta Pixel, Google Ads |

### Consent Mode v2 (Google)

```typescript
// Before consent is given
gtag('consent', 'default', {
  'ad_storage': 'denied',
  'ad_user_data': 'denied',
  'ad_personalization': 'denied',
  'analytics_storage': 'denied',
});

// After consent is given
gtag('consent', 'update', {
  'ad_storage': 'granted',
  'ad_user_data': 'granted',
  'ad_personalization': 'granted',
  'analytics_storage': 'granted',
});
```

### Meta Limited Data Use (LDU)

```typescript
// For California users (CCPA)
fbq('dataProcessingOptions', ['LDU'], 0, 0);

// For all others
fbq('dataProcessingOptions', []);
```

---

## Performance Metrics

### Core Metrics

| Metric | Formula | Benchmark |
|--------|---------|-----------|
| **CTR** | Clicks / Impressions | 1-3% (Facebook), 2-5% (Google Search) |
| **CPC** | Spend / Clicks | $0.5-2 (varies by industry) |
| **CPM** | (Spend / Impressions) x 1000 | $5-15 (Facebook) |
| **CPA** | Spend / Conversions | Depends on LTV |
| **ROAS** | Revenue / Ad Spend | > 3x (healthy) |
| **CAC** | Total Marketing Cost / New Customers | < LTV/3 |

### Attribution Windows

| Platform | Default Click | Default View |
|----------|---------------|--------------|
| Meta | 7 days | 1 day |
| Google Ads | 30 days | — |
| TikTok | 7 days | 1 day |

---

## Testing

### Debug Mode

**Meta Pixel:**
```javascript
// In browser console
fbq('set', 'autoConfig', false, 'PIXEL_ID');

// Or use Meta Pixel Helper extension
```

**Google Ads:**
```javascript
// Preview mode in GTM
// Or Google Tag Assistant extension
```

### Test Events

**Meta:**
1. Events Manager → Test Events
2. Enter Test Event Code
3. Perform the action on site
4. Verify receipt in Events Manager

**Google Ads:**
1. GTM Preview mode
2. Perform the conversion
3. Verify in Tag Assistant

---

## File Structure

```
lib/marketing/
├── index.ts              # Unified marketing client
├── types.ts              # Event types
├── config.ts             # Platform configuration
├── pixels/
│   ├── meta.ts           # Meta Pixel + CAPI
│   ├── google-ads.ts     # Google Ads gtag
│   ├── tiktok.ts         # TikTok Pixel
│   └── index.ts
├── events/
│   ├── ecommerce.ts      # AddToCart, Purchase, etc.
│   ├── lead-gen.ts       # Lead, Registration
│   └── index.ts
├── attribution/
│   ├── utm.ts            # UTM handling
│   └── first-touch.ts    # First-touch storage
└── consent/
    ├── manager.ts        # Consent state
    └── google-consent-mode.ts
```

---

## Implementation Checklist

### Basic (MVP)

- [ ] Meta Pixel installed
- [ ] PageView fires correctly
- [ ] Purchase event configured
- [ ] Lead/CompleteRegistration configured
- [ ] UTM parameters captured

### Advanced

- [ ] Conversions API (CAPI) configured
- [ ] Event deduplication working
- [ ] Google Ads conversions configured
- [ ] Consent Mode v2 implemented
- [ ] Enhanced Conversions enabled
- [ ] Server-side events verified

### Enterprise

- [ ] TikTok Pixel (if relevant)
- [ ] LinkedIn Insight Tag (B2B)
- [ ] Offline conversions upload
- [ ] Custom audiences from CRM
- [ ] Data warehouse integration

---

## Related Skills

- `analytics-methodology` — AJTBD + Unit Economics
- `references/events.md` — Event taxonomy
- `references/implementation.md` — Technical patterns
