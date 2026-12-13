# Marketing Platform Configs

Platform-specific configuration for ad tracking pixels, server-side APIs, and event mappings.

## Supported Platforms

| Platform | Client-Side | Server-Side | Events |
|----------|------------|-------------|--------|
| Meta (Facebook/Instagram) | Meta Pixel | Conversions API (CAPI) | 12 standard |
| Google Ads | gtag.js | Enhanced Conversions | 7 standard |
| TikTok | TikTok Pixel | Events API | 9 standard |
| LinkedIn | Insight Tag | — | 3 standard |

## File Structure

```
lib/marketing/
├── index.ts              # Unified client, re-exports
├── types.ts              # All platform type definitions
├── config.ts             # Environment-based config
├── pixels/
│   ├── meta.ts           # Meta Pixel class
│   ├── google-ads.ts     # Google Ads gtag class
│   └── [platform].ts     # Additional platforms
├── events/
│   ├── ecommerce.ts      # Purchase, AddToCart, Checkout
│   └── lead-gen.ts       # Lead, Registration, Trial, Subscribe
├── attribution/
│   └── utm.ts            # UTM capture, first/last touch
├── consent/              # If --consent-mode
│   └── manager.ts        # GDPR consent manager
└── server/               # If --with-capi
    └── meta-capi.ts      # Meta Conversions API
```

## Environment Variables

```bash
# Meta (Facebook/Instagram)
NEXT_PUBLIC_META_PIXEL_ID=         # Client-side pixel
META_CAPI_ACCESS_TOKEN=            # Server-side only (CAPI)

# Google Ads
NEXT_PUBLIC_GOOGLE_ADS_ID=         # AW-XXXXXXXXX format
GOOGLE_ADS_CONVERSION_LABEL=       # For specific conversions

# TikTok (if enabled)
NEXT_PUBLIC_TIKTOK_PIXEL_ID=

# LinkedIn (if enabled)
NEXT_PUBLIC_LINKEDIN_PARTNER_ID=
```

---

## Meta Pixel

### Type Definitions

```typescript
type MetaEventName =
  | 'PageView' | 'ViewContent' | 'Search' | 'AddToCart'
  | 'AddToWishlist' | 'InitiateCheckout' | 'AddPaymentInfo'
  | 'Purchase' | 'Lead' | 'CompleteRegistration'
  | 'Subscribe' | 'StartTrial';

interface MetaEventParams {
  content_ids?: string[];
  content_type?: string;
  content_name?: string;
  content_category?: string;
  value?: number;
  currency?: string;
  num_items?: number;
  search_string?: string;
  status?: string;
  predicted_ltv?: number;
}
```

### Initialization Pattern

1. Load via script injection: `https://connect.facebook.net/en_US/fbevents.js`
2. Call `fbq('init', pixelId)` then `fbq('track', 'PageView')`
3. Track standard events: `fbq('track', eventName, params, { eventID: eventId })`
4. Track custom events: `fbq('trackCustom', eventName, params, { eventID: eventId })`

### Pixel Class Pattern

```typescript
declare global {
  interface Window {
    fbq: (...args: unknown[]) => void;
    _fbq: unknown;
  }
}

class MetaPixel {
  private initialized = false;

  init(): void {
    if (this.initialized || !config.meta.enabled) return;
    if (typeof window === 'undefined') return;

    // Load Facebook Pixel snippet
    (function(f: Window, b: Document, e: string, v: string) {
      if (f.fbq) return;
      const n: any = f.fbq = function() {
        n.callMethod ? n.callMethod.apply(n, arguments) : n.queue.push(arguments);
      };
      if (!f._fbq) f._fbq = n;
      n.push = n; n.loaded = true; n.version = '2.0'; n.queue = [];
      const t = b.createElement(e) as HTMLScriptElement;
      t.async = true; t.src = v;
      const s = b.getElementsByTagName(e)[0];
      s.parentNode?.insertBefore(t, s);
    })(window, document, 'script', 'https://connect.facebook.net/en_US/fbevents.js');

    window.fbq('init', config.meta.pixelId);
    window.fbq('track', 'PageView');
    this.initialized = true;
  }

  track(event: MetaEventName, params?: MetaEventParams, eventId?: string): void {
    if (!config.meta.enabled || typeof window === 'undefined') return;
    const options = eventId ? { eventID: eventId } : undefined;
    window.fbq('track', event, params, options);
  }

  trackCustom(eventName: string, params?: Record<string, unknown>, eventId?: string): void {
    if (!config.meta.enabled || typeof window === 'undefined') return;
    const options = eventId ? { eventID: eventId } : undefined;
    window.fbq('trackCustom', eventName, params, options);
  }
}
```

### Server-Side (Conversions API / CAPI)

**Endpoint:** `https://graph.facebook.com/v18.0/{pixelId}/events`

**Method:** POST with `{ data: [event], access_token: token }`

**Deduplication:** `event_id` must match client-side `eventID`

**User Data Fields (hashed with SHA-256):**

| Field | Description | Required |
|-------|-------------|----------|
| `em` | Hashed email(s) | Recommended |
| `ph` | Hashed phone(s) | Recommended |
| `fbc` | Facebook click ID (from `_fbc` cookie) | If available |
| `fbp` | Facebook browser ID (from `_fbp` cookie) | If available |
| `client_ip_address` | User IP | Recommended |
| `client_user_agent` | User agent string | Recommended |

```typescript
interface CAPIEvent {
  event_name: string;
  event_time: number;
  event_id: string;          // Must match client eventID
  user_data: {
    em?: string[];           // SHA-256 hashed emails
    ph?: string[];           // SHA-256 hashed phones
    client_ip_address?: string;
    client_user_agent?: string;
    fbc?: string;            // Facebook click ID
    fbp?: string;            // Facebook browser ID
  };
  custom_data?: Record<string, unknown>;
  action_source: 'website';
}

async function sendToCAPI(event: CAPIEvent): Promise<void> {
  const pixelId = process.env.META_PIXEL_ID;
  const accessToken = process.env.META_CAPI_ACCESS_TOKEN;
  if (!pixelId || !accessToken) return;

  const url = `https://graph.facebook.com/v18.0/${pixelId}/events`;
  await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      data: [event],
      access_token: accessToken,
    }),
  });
}
```

---

## Google Ads

### Type Definitions

```typescript
type GoogleAdsEventName =
  | 'conversion' | 'page_view' | 'purchase' | 'sign_up'
  | 'generate_lead' | 'begin_checkout' | 'add_to_cart';

interface GoogleAdsEventParams {
  send_to?: string;
  value?: number;
  currency?: string;
  transaction_id?: string;
  items?: GoogleAdsItem[];
}

interface GoogleAdsItem {
  id: string;
  name: string;
  price: number;
  quantity: number;
  category?: string;
}
```

### Initialization Pattern

1. Load: `https://www.googletagmanager.com/gtag/js?id={conversionId}`
2. Init: `gtag('js', new Date())` then `gtag('config', conversionId)`
3. Track events: `gtag('event', eventName, params)`
4. Track conversions: `gtag('event', 'conversion', { send_to: 'AW-XXX/label', ...params })`

### Pixel Class Pattern

```typescript
declare global {
  interface Window {
    gtag: (...args: unknown[]) => void;
    dataLayer: unknown[];
  }
}

class GoogleAdsPixel {
  private initialized = false;

  init(): void {
    if (this.initialized || !config.googleAds.enabled) return;
    if (typeof window === 'undefined') return;

    const script = document.createElement('script');
    script.async = true;
    script.src = `https://www.googletagmanager.com/gtag/js?id=${config.googleAds.conversionId}`;
    document.head.appendChild(script);

    window.dataLayer = window.dataLayer || [];
    window.gtag = function gtag() {
      window.dataLayer.push(arguments);
    };
    window.gtag('js', new Date());
    window.gtag('config', config.googleAds.conversionId);
    this.initialized = true;
  }

  trackConversion(conversionLabel: string, params?: GoogleAdsEventParams): void {
    if (!config.googleAds.enabled || typeof window === 'undefined') return;
    window.gtag('event', 'conversion', {
      send_to: `${config.googleAds.conversionId}/${conversionLabel}`,
      ...params,
    });
  }

  track(event: GoogleAdsEventName, params?: GoogleAdsEventParams): void {
    if (!config.googleAds.enabled || typeof window === 'undefined') return;
    window.gtag('event', event, params);
  }
}
```

### Enhanced Conversions

- Requires passing hashed user data with conversion events
- Set `enhanced_conversions: true` in gtag config
- Send `user_data` object with hashed email/phone alongside conversion events
- Google matches conversions to ad clicks using the hashed data

---

## TikTok Pixel

### Type Definitions

```typescript
type TikTokEventName =
  | 'ViewContent' | 'ClickButton' | 'Search' | 'AddToCart'
  | 'InitiateCheckout' | 'CompletePayment' | 'PlaceAnOrder'
  | 'Subscribe' | 'CompleteRegistration';

interface TikTokEventParams {
  content_id?: string;
  content_type?: string;
  content_name?: string;
  quantity?: number;
  price?: number;
  value?: number;
  currency?: string;
  query?: string;
  description?: string;
}
```

### Initialization Pattern

1. Load TikTok pixel script (analytics.js snippet)
2. Call `ttq.load(pixelId)` then `ttq.page()`
3. Track events: `ttq.track(eventName, params)`

### Pixel Class Pattern

```typescript
declare global {
  interface Window {
    ttq: {
      load: (pixelId: string) => void;
      page: () => void;
      track: (event: string, params?: Record<string, unknown>) => void;
    };
  }
}

class TikTokPixel {
  private initialized = false;

  init(): void {
    if (this.initialized || !config.tiktok.enabled) return;
    if (typeof window === 'undefined') return;

    // Load TikTok Pixel snippet (similar pattern to Meta)
    // ... script injection ...

    window.ttq.load(config.tiktok.pixelId);
    window.ttq.page();
    this.initialized = true;
  }

  track(event: TikTokEventName, params?: TikTokEventParams): void {
    if (!config.tiktok.enabled || typeof window === 'undefined') return;
    window.ttq.track(event, params);
  }
}
```

---

## Event Mapping (Cross-Platform)

| Action | Meta Event | Google Event | TikTok Event |
|--------|-----------|-------------|--------------|
| Page View | PageView | page_view | (auto via ttq.page) |
| Registration | CompleteRegistration | sign_up | CompleteRegistration |
| Lead/Inquiry | Lead | generate_lead | ClickButton |
| View Product | ViewContent | view_item | ViewContent |
| Search | Search | search | Search |
| Add to Cart | AddToCart | add_to_cart | AddToCart |
| Start Checkout | InitiateCheckout | begin_checkout | InitiateCheckout |
| Add Payment | AddPaymentInfo | add_payment_info | — |
| Purchase | Purchase | purchase | CompletePayment |
| Place Order | — | — | PlaceAnOrder |
| Subscribe | Subscribe | purchase | Subscribe |
| Start Trial | StartTrial | — | — |

### Unified Event Helper

```typescript
function generateEventId(): string {
  return `${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
}
```

Use the same `event_id` across all platforms for a single user action to enable cross-platform deduplication and attribution analysis.

---

## UTM Attribution

### Standard Parameters

| Parameter | Purpose | Example |
|-----------|---------|---------|
| utm_source | Traffic source | facebook, google, newsletter |
| utm_medium | Marketing medium | cpc, email, social |
| utm_campaign | Campaign name | summer_sale_2025 |
| utm_term | Keyword (paid search) | running+shoes |
| utm_content | Ad variant (A/B) | headline_v2 |

### Attribution Models

| Model | When to Use | Implementation |
|-------|-------------|----------------|
| First Touch | Awareness campaigns, top of funnel | Store on first visit, 30-day expiry |
| Last Touch | Performance campaigns, bottom of funnel | Capture on every visit |
| Linear | Long sales cycles | Distribute credit equally |

### First-Touch Implementation

```typescript
const UTM_PARAMS = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content'] as const;
const UTM_STORAGE_KEY = 'marketing_first_touch';
const UTM_EXPIRY_DAYS = 30;

interface UTMData {
  utm_source?: string;
  utm_medium?: string;
  utm_campaign?: string;
  utm_term?: string;
  utm_content?: string;
  landing_page: string;
  referrer: string;
  captured_at: string;
}

function captureUTM(): UTMData | null {
  if (typeof window === 'undefined') return null;
  const params = new URLSearchParams(window.location.search);
  const utm: Partial<UTMData> = {};
  UTM_PARAMS.forEach(param => {
    const value = params.get(param);
    if (value) utm[param] = value;
  });
  return {
    ...utm,
    landing_page: window.location.pathname,
    referrer: document.referrer,
    captured_at: new Date().toISOString(),
  } as UTMData;
}

function saveFirstTouch(): void {
  if (typeof window === 'undefined') return;
  if (localStorage.getItem(UTM_STORAGE_KEY)) return; // Don't overwrite
  const utm = captureUTM();
  if (utm?.utm_source) {
    localStorage.setItem(UTM_STORAGE_KEY, JSON.stringify(utm));
  }
}

function getFirstTouch(): UTMData | null {
  if (typeof window === 'undefined') return null;
  const stored = localStorage.getItem(UTM_STORAGE_KEY);
  if (!stored) return null;
  try {
    const utm = JSON.parse(stored) as UTMData;
    const capturedDate = new Date(utm.captured_at);
    const expiryDate = new Date(capturedDate.getTime() + UTM_EXPIRY_DAYS * 24 * 60 * 60 * 1000);
    if (new Date() > expiryDate) {
      localStorage.removeItem(UTM_STORAGE_KEY);
      return null;
    }
    return utm;
  } catch {
    return null;
  }
}
```

---

## Consent Mode (GDPR)

### Google Consent Mode v2

```typescript
// Before consent is given (default state)
gtag('consent', 'default', {
  ad_storage: 'denied',
  ad_user_data: 'denied',
  ad_personalization: 'denied',
  analytics_storage: 'denied',
});

// After user grants consent
gtag('consent', 'update', {
  analytics_storage: 'granted' | 'denied',
  ad_storage: 'granted' | 'denied',
  ad_user_data: 'granted' | 'denied',
  ad_personalization: 'granted' | 'denied',
});
```

### Consent States

| State | Meaning | Pixel Behavior |
|-------|---------|----------------|
| granted | User consented | Full tracking |
| denied | User declined | No tracking / cookieless pings only |
| pending | Not yet asked | Depends on default config |

### Meta Limited Data Use (LDU)

```typescript
// For California users (CCPA)
fbq('dataProcessingOptions', ['LDU'], 0, 0);

// For all other users
fbq('dataProcessingOptions', []);
```

### Consent Manager Pattern

```typescript
type ConsentState = 'granted' | 'denied' | 'pending';

interface ConsentPreferences {
  analytics: ConsentState;
  marketing: ConsentState;
  updated_at: string;
}

const CONSENT_KEY = 'consent_preferences';

function getConsent(): ConsentPreferences {
  if (typeof window === 'undefined') {
    return { analytics: 'pending', marketing: 'pending', updated_at: '' };
  }
  const stored = localStorage.getItem(CONSENT_KEY);
  if (stored) return JSON.parse(stored);
  return { analytics: 'pending', marketing: 'pending', updated_at: '' };
}

function setConsent(preferences: Omit<ConsentPreferences, 'updated_at'>): void {
  const consent: ConsentPreferences = {
    ...preferences,
    updated_at: new Date().toISOString(),
  };
  localStorage.setItem(CONSENT_KEY, JSON.stringify(consent));

  // Sync with Google Consent Mode
  if (typeof window !== 'undefined' && window.gtag) {
    window.gtag('consent', 'update', {
      analytics_storage: preferences.analytics,
      ad_storage: preferences.marketing,
      ad_user_data: preferences.marketing,
      ad_personalization: preferences.marketing,
    });
  }
}
```

---

## Deduplication Strategy

Use a shared `event_id` across client-side and server-side to prevent double-counting:

1. Generate unique `event_id` on client before firing any event
2. Pass to Meta Pixel via `{ eventID: eventId }` option
3. Pass the same ID to CAPI via the `event_id` field
4. Meta deduplicates events with matching `event_id` within a 48-hour window

```typescript
function generateEventId(): string {
  return `${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
}

// Client-side
const eventId = generateEventId();
fbq('track', 'Purchase', params, { eventID: eventId });

// Server-side (same event)
await sendToCAPI({
  event_name: 'Purchase',
  event_id: eventId,  // Same ID as client
  event_time: Math.floor(Date.now() / 1000),
  user_data: { /* hashed user data */ },
  custom_data: params,
  action_source: 'website',
});
```

---

## Config Pattern

```typescript
// lib/marketing/config.ts

export const marketingConfig = {
  meta: {
    pixelId: process.env.NEXT_PUBLIC_META_PIXEL_ID || '',
    enabled: !!process.env.NEXT_PUBLIC_META_PIXEL_ID,
    capiEnabled: !!process.env.META_CAPI_ACCESS_TOKEN,
    capiToken: process.env.META_CAPI_ACCESS_TOKEN || '',
  },
  googleAds: {
    conversionId: process.env.NEXT_PUBLIC_GOOGLE_ADS_ID || '',
    enabled: !!process.env.NEXT_PUBLIC_GOOGLE_ADS_ID,
    enhancedConversions: !!process.env.GOOGLE_ADS_ENHANCED_CONVERSIONS,
  },
  tiktok: {
    pixelId: process.env.NEXT_PUBLIC_TIKTOK_PIXEL_ID || '',
    enabled: !!process.env.NEXT_PUBLIC_TIKTOK_PIXEL_ID,
  },
  linkedin: {
    partnerId: process.env.NEXT_PUBLIC_LINKEDIN_PARTNER_ID || '',
    enabled: !!process.env.NEXT_PUBLIC_LINKEDIN_PARTNER_ID,
  },
  debug: process.env.NODE_ENV === 'development',
};
```

---

## ROAS Calculation

```
ROAS = Revenue from Ads / Ad Spend

Example:
- Ad Spend: $1,000
- Revenue attributed: $5,000
- ROAS = 5.0x (500%)
```

### Target ROAS by Channel

| Channel | Consumer Target | B2B Target |
|---------|----------------|------------|
| Meta Ads | 3-5x | 5-10x |
| Google Search | 4-8x | 6-12x |
| Google Display | 2-4x | 3-6x |
| TikTok | 2-4x (awareness), 3-6x (conversion) | N/A |

### Attribution Windows

| Platform | Default Click Window | Default View Window |
|----------|---------------------|---------------------|
| Meta | 7 days | 1 day |
| Google Ads | 30 days | — |
| TikTok | 7 days | 1 day |

---

## React Integration

### MarketingProvider Component

```typescript
// lib/marketing/react/MarketingProvider.tsx
'use client';

import { useEffect } from 'react';
import { marketing } from '../index';

export function MarketingProvider({ children }: { children: React.ReactNode }) {
  useEffect(() => {
    marketing.init();
  }, []);

  return <>{children}</>;
}
```

### Layout Integration

```typescript
// Add to root layout, AFTER ConsentBanner if using consent mode
import { MarketingProvider } from '@/lib/marketing/react/MarketingProvider';

export default function RootLayout({ children }) {
  return (
    <html>
      <body>
        <ConsentBanner />          {/* If --consent-mode */}
        <MarketingProvider>
          {children}
        </MarketingProvider>
      </body>
    </html>
  );
}
```

### Unified Client Pattern

```typescript
// lib/marketing/index.ts
import { metaPixel } from './pixels/meta';
import { googleAds } from './pixels/google-ads';
import { saveFirstTouch, getFirstTouch, getLastTouch } from './attribution/utm';
import { marketingConfig } from './config';

export * from './events/ecommerce';
export * from './events/lead-gen';
export { getFirstTouch, getLastTouch } from './attribution/utm';

class Marketing {
  init(): void {
    if (typeof window === 'undefined') return;
    saveFirstTouch();
    metaPixel.init();
    googleAds.init();
    // tiktokPixel.init(); // If TikTok enabled
  }
}

export const marketing = new Marketing();
export { marketingConfig } from './config';
```

---

## Integration with Product Analytics

When both `/init-analytics` and `/init-references/marketing-analytics.md` are used in the same project:

| Concern | Product Analytics | Marketing Analytics |
|---------|-------------------|---------------------|
| SDK | Mixpanel / Amplitude | Meta Pixel / gtag.js |
| Purpose | Measures user behavior | Measures ad attribution |
| Events | Product-centric (feature usage) | Conversion-centric (purchase, lead) |
| Schema | Custom event taxonomy | Platform-standard events |
| Server | Optional (product data) | CAPI (ad attribution) |

Both fire on the same user action (e.g., purchase) but serve different purposes. Keep them in separate modules with separate event schemas.

```typescript
// In your purchase handler - fire BOTH
import { trackPurchaseCompleted } from '@/lib/analytics/events';  // Product
import { trackPurchase } from '@/lib/marketing';                   // Marketing

async function handlePurchase(order: Order) {
  // Product analytics (Mixpanel/Amplitude) - measures user behavior
  trackPurchaseCompleted({
    transaction_id: order.id,
    revenue: order.total,
    currency: order.currency,
  });

  // Marketing analytics (Meta/Google) - measures ad attribution
  trackPurchase({
    transaction_id: order.id,
    value: order.total,
    currency: order.currency,
    items: order.items,
  });
}
```

---

## Testing and Debugging

### Debug Mode

All pixel classes include debug logging when `NODE_ENV === 'development'`:

```typescript
if (marketingConfig.debug) {
  console.log(`[Meta Pixel] ${event}`, params, eventId ? `(ID: ${eventId})` : '');
}
```

### Platform-Specific Testing

| Platform | Debug Tool | Steps |
|----------|-----------|-------|
| Meta | Meta Pixel Helper (Chrome extension) | Install extension, visit site, check events |
| Meta | Events Manager > Test Events | Enter test code, perform action, verify |
| Google | Google Tag Assistant (Chrome extension) | Enable preview, check tag firing |
| Google | GTM Preview Mode | Debug container in real-time |
| TikTok | TikTok Pixel Helper | Similar to Meta Pixel Helper |

### CAPI Verification

1. Send test event via CAPI with `test_event_code` parameter
2. Check Events Manager > Test Events for server-side events
3. Verify deduplication: client + server events with same `event_id` should show as single event

---

## Related Skills

- `references/marketing-analytics.md` — Full marketing analytics knowledge (platforms, metrics, strategy)
- `analytics-methodology` — AJTBD + Unit Economics framework
- `references/events.md` — Product event taxonomy and schemas
- `references/implementation.md` — Technical implementation patterns
- `ad-generation-methodology` — Meta campaign structure, audience JSON, creative specs
- `ad-generation-methodology` — Google campaign structure, keyword format, RSA/PMax specs
