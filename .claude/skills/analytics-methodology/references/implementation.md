# Analytics Implementation

Technical patterns for implementing product analytics in TypeScript/React projects with multiple providers (Mixpanel, Amplitude, GTM/GA4).

## Project Structure

```
lib/analytics/
├── index.ts              # Unified exports
├── types.ts              # Event types and interfaces
├── config.ts             # Provider configuration
├── validation.ts         # Runtime parameter validation
├── providers/
│   ├── index.ts          # Provider exports
│   ├── gtm.ts            # Google Tag Manager / GA4
│   ├── mixpanel.ts       # Mixpanel client
│   └── amplitude.ts      # Amplitude client
├── events/
│   ├── index.ts          # All event exports
│   ├── auth.ts           # Authentication events
│   ├── activation.ts     # Activation events
│   ├── job.ts            # Job lifecycle events
│   └── monetization.ts   # Revenue events
└── utils/
    ├── utm.ts            # UTM parameter handling
    ├── attribution.ts    # First-touch attribution
    └── debug.ts          # Debug mode utilities

product/analytics/
├── events-schema.json    # Source of truth
└── README.md             # Analytics documentation
```

---

## Configuration

### Environment Variables

```bash
# .env.local
NEXT_PUBLIC_GTM_ID=GTM-XXXXXX
NEXT_PUBLIC_GA4_ID=G-XXXXXXXXXX
NEXT_PUBLIC_MIXPANEL_TOKEN=your_token_here
NEXT_PUBLIC_AMPLITUDE_API_KEY=your_api_key_here

# Optional
NEXT_PUBLIC_ANALYTICS_DEBUG=true
NEXT_PUBLIC_ANALYTICS_DISABLED=false
```

### Config File

```typescript
// lib/analytics/config.ts
export const analyticsConfig = {
  gtm: {
    containerId: process.env.NEXT_PUBLIC_GTM_ID || '',
    enabled: !!process.env.NEXT_PUBLIC_GTM_ID,
  },
  ga4: {
    measurementId: process.env.NEXT_PUBLIC_GA4_ID || '',
    enabled: !!process.env.NEXT_PUBLIC_GA4_ID,
  },
  mixpanel: {
    token: process.env.NEXT_PUBLIC_MIXPANEL_TOKEN || '',
    enabled: !!process.env.NEXT_PUBLIC_MIXPANEL_TOKEN,
    options: {
      debug: process.env.NODE_ENV === 'development',
      track_pageview: false, // Manual control
      persistence: 'localStorage',
    },
  },
  amplitude: {
    apiKey: process.env.NEXT_PUBLIC_AMPLITUDE_API_KEY || '',
    enabled: !!process.env.NEXT_PUBLIC_AMPLITUDE_API_KEY,
    options: {
      defaultTracking: {
        sessions: true,
        pageViews: false, // Manual control
        formInteractions: false,
        fileDownloads: false,
      },
    },
  },
  debug: process.env.NEXT_PUBLIC_ANALYTICS_DEBUG === 'true',
  disabled: process.env.NEXT_PUBLIC_ANALYTICS_DISABLED === 'true',
};
```

---

## Type Definitions

### Base Types

```typescript
// lib/analytics/types.ts

// Base parameters included in all events
export interface BaseEventParams {
  event_version: string;
  timestamp?: string;
  session_id?: string;
}

// User identification
export interface UserIdentity {
  user_id?: string;
  email?: string;
  name?: string;
  created_at?: string;
  [key: string]: unknown;
}

// Auth events
export interface SignUpParams extends BaseEventParams {
  method: 'email' | 'google' | 'apple' | 'github';
  source?: string;
  referral_code?: string;
}

export interface SignInParams extends BaseEventParams {
  method: 'email' | 'google' | 'apple' | 'github';
}

// Job events
export interface JobEventParams extends BaseEventParams {
  job_id: string;
  job_type?: 'frequency' | 'sequential';
}

export interface JobStepCompletedParams extends JobEventParams {
  step_name: string;
  step_number: number;
  total_steps?: number;
  duration_ms?: number;
}

export interface JobCompletedParams extends JobEventParams {
  duration_ms: number;
  outcome_metric?: string;
  outcome_value?: number;
}

export interface JobAbandonedParams extends JobEventParams {
  last_step: string;
  abandonment_reason?: string;
}

// Activation events
export interface FirstValueDeliveredParams extends BaseEventParams {
  value_type: string;
  time_from_signup_ms: number;
}

// Monetization events
export interface PurchaseCompletedParams extends BaseEventParams {
  transaction_id: string;
  revenue: number; // In cents
  currency: string;
  product_id?: string;
  product_name?: string;
  plan_type?: string;
}

// Error events
export interface ErrorOccurredParams extends BaseEventParams {
  error_type: string;
  error_code?: string;
  error_message?: string;
  context?: Record<string, unknown>;
}

// Event name union type
export type EventName =
  | 'sign_up'
  | 'sign_in'
  | 'sign_out'
  | 'first_value_delivered'
  | 'job_discovered'
  | 'job_activated'
  | 'job_step_completed'
  | 'job_completed'
  | 'job_abandoned'
  | 'purchase_initiated'
  | 'purchase_completed'
  | 'session_start'
  | 'page_viewed'
  | 'error_occurred';

// Event params mapping
export interface EventParamsMap {
  sign_up: SignUpParams;
  sign_in: SignInParams;
  sign_out: BaseEventParams;
  first_value_delivered: FirstValueDeliveredParams;
  job_discovered: JobEventParams & { discovery_source: string };
  job_activated: JobEventParams & { time_to_activate_ms: number };
  job_step_completed: JobStepCompletedParams;
  job_completed: JobCompletedParams;
  job_abandoned: JobAbandonedParams;
  purchase_initiated: PurchaseCompletedParams;
  purchase_completed: PurchaseCompletedParams;
  session_start: BaseEventParams & { is_first_session: boolean };
  page_viewed: BaseEventParams & { page_name: string; page_path: string };
  error_occurred: ErrorOccurredParams;
}
```

---

## Provider Implementations

### GTM / GA4

```typescript
// lib/analytics/providers/gtm.ts
import { analyticsConfig } from '../config';
import type { EventName, EventParamsMap, UserIdentity } from '../types';

declare global {
  interface Window {
    dataLayer: unknown[];
    gtag: (...args: unknown[]) => void;
  }
}

class GTMProvider {
  private initialized = false;

  init(): void {
    if (this.initialized || !analyticsConfig.gtm.enabled) return;

    // GTM script injection
    const script = document.createElement('script');
    script.innerHTML = `
      (function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':
      new Date().getTime(),event:'gtm.js'});var f=d.getElementsByTagName(s)[0],
      j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src=
      'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);
      })(window,document,'script','dataLayer','${analyticsConfig.gtm.containerId}');
    `;
    document.head.appendChild(script);

    // Initialize gtag for GA4
    window.dataLayer = window.dataLayer || [];
    window.gtag = function gtag() {
      window.dataLayer.push(arguments);
    };
    window.gtag('js', new Date());
    window.gtag('config', analyticsConfig.ga4.measurementId);

    this.initialized = true;
  }

  identify(identity: UserIdentity): void {
    if (!analyticsConfig.gtm.enabled) return;

    window.gtag('config', analyticsConfig.ga4.measurementId, {
      user_id: identity.user_id,
    });

    window.dataLayer.push({
      event: 'user_identified',
      user_id: identity.user_id,
      ...identity,
    });
  }

  track<T extends EventName>(event: T, params: EventParamsMap[T]): void {
    if (!analyticsConfig.gtm.enabled) return;

    window.dataLayer.push({
      event,
      ...params,
    });

    // Also send to GA4 directly for some events
    if (event === 'purchase_completed') {
      window.gtag('event', 'purchase', {
        transaction_id: (params as EventParamsMap['purchase_completed']).transaction_id,
        value: (params as EventParamsMap['purchase_completed']).revenue / 100,
        currency: (params as EventParamsMap['purchase_completed']).currency,
      });
    }
  }

  page(name: string, path: string): void {
    if (!analyticsConfig.gtm.enabled) return;

    window.gtag('event', 'page_view', {
      page_title: name,
      page_location: window.location.href,
      page_path: path,
    });
  }
}

export const gtm = new GTMProvider();
```

### Mixpanel

```typescript
// lib/analytics/providers/mixpanel.ts
import mixpanel from 'mixpanel-browser';
import { analyticsConfig } from '../config';
import type { EventName, EventParamsMap, UserIdentity } from '../types';

class MixpanelProvider {
  private initialized = false;

  init(): void {
    if (this.initialized || !analyticsConfig.mixpanel.enabled) return;

    mixpanel.init(analyticsConfig.mixpanel.token, analyticsConfig.mixpanel.options);
    this.initialized = true;
  }

  identify(identity: UserIdentity): void {
    if (!analyticsConfig.mixpanel.enabled) return;

    if (identity.user_id) {
      mixpanel.identify(identity.user_id);
    }

    const { user_id, ...properties } = identity;
    mixpanel.people.set(properties);
  }

  track<T extends EventName>(event: T, params: EventParamsMap[T]): void {
    if (!analyticsConfig.mixpanel.enabled) return;

    // Convert snake_case event to Title Case for Mixpanel
    const mixpanelEvent = event
      .split('_')
      .map(word => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');

    mixpanel.track(mixpanelEvent, params);
  }

  page(name: string, path: string): void {
    if (!analyticsConfig.mixpanel.enabled) return;

    mixpanel.track('Page Viewed', {
      page_name: name,
      page_path: path,
    });
  }

  reset(): void {
    if (!analyticsConfig.mixpanel.enabled) return;
    mixpanel.reset();
  }
}

export const mp = new MixpanelProvider();
```

### Amplitude

```typescript
// lib/analytics/providers/amplitude.ts
import * as amplitude from '@amplitude/analytics-browser';
import { analyticsConfig } from '../config';
import type { EventName, EventParamsMap, UserIdentity } from '../types';

class AmplitudeProvider {
  private initialized = false;

  init(): void {
    if (this.initialized || !analyticsConfig.amplitude.enabled) return;

    amplitude.init(analyticsConfig.amplitude.apiKey, undefined, analyticsConfig.amplitude.options);
    this.initialized = true;
  }

  identify(identity: UserIdentity): void {
    if (!analyticsConfig.amplitude.enabled) return;

    if (identity.user_id) {
      amplitude.setUserId(identity.user_id);
    }

    const { user_id, ...properties } = identity;
    const identifyObj = new amplitude.Identify();

    Object.entries(properties).forEach(([key, value]) => {
      if (value !== undefined) {
        identifyObj.set(key, value);
      }
    });

    amplitude.identify(identifyObj);
  }

  track<T extends EventName>(event: T, params: EventParamsMap[T]): void {
    if (!analyticsConfig.amplitude.enabled) return;

    // Convert snake_case event to Title Case for Amplitude
    const amplitudeEvent = event
      .split('_')
      .map(word => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ');

    amplitude.track(amplitudeEvent, params);
  }

  page(name: string, path: string): void {
    if (!analyticsConfig.amplitude.enabled) return;

    amplitude.track('Page Viewed', {
      page_name: name,
      page_path: path,
    });
  }

  setGroup(groupType: string, groupValue: string): void {
    if (!analyticsConfig.amplitude.enabled) return;
    amplitude.setGroup(groupType, groupValue);
  }

  reset(): void {
    if (!analyticsConfig.amplitude.enabled) return;
    amplitude.reset();
  }
}

export const amp = new AmplitudeProvider();
```

---

## Unified Analytics Client

```typescript
// lib/analytics/index.ts
import { gtm } from './providers/gtm';
import { mp } from './providers/mixpanel';
import { amp } from './providers/amplitude';
import { analyticsConfig } from './config';
import type { EventName, EventParamsMap, UserIdentity } from './types';

class Analytics {
  private debug = analyticsConfig.debug;
  private disabled = analyticsConfig.disabled;

  init(): void {
    if (this.disabled) {
      console.log('[Analytics] Disabled');
      return;
    }

    gtm.init();
    mp.init();
    amp.init();

    if (this.debug) {
      console.log('[Analytics] Initialized');
    }
  }

  identify(identity: UserIdentity): void {
    if (this.disabled) return;

    if (this.debug) {
      console.log('[Analytics] Identify:', identity);
    }

    gtm.identify(identity);
    mp.identify(identity);
    amp.identify(identity);
  }

  track<T extends EventName>(event: T, params: EventParamsMap[T]): void {
    if (this.disabled) return;

    const enrichedParams = {
      ...params,
      event_version: params.event_version || '1.0',
      timestamp: new Date().toISOString(),
    };

    if (this.debug) {
      console.log(`[Analytics] Track: ${event}`, enrichedParams);
    }

    gtm.track(event, enrichedParams);
    mp.track(event, enrichedParams);
    amp.track(event, enrichedParams);
  }

  page(name: string, path: string): void {
    if (this.disabled) return;

    if (this.debug) {
      console.log(`[Analytics] Page: ${name}`, path);
    }

    gtm.page(name, path);
    mp.page(name, path);
    amp.page(name, path);
  }

  reset(): void {
    if (this.disabled) return;

    mp.reset();
    amp.reset();

    if (this.debug) {
      console.log('[Analytics] Reset');
    }
  }
}

export const analytics = new Analytics();

// Re-export types
export * from './types';
export { analyticsConfig } from './config';
```

---

## Event Functions

### Auth Events

```typescript
// lib/analytics/events/auth.ts
import { analytics } from '../index';
import type { SignUpParams, SignInParams } from '../types';

export function trackSignUp(params: Omit<SignUpParams, 'event_version'>): void {
  analytics.track('sign_up', {
    ...params,
    event_version: '1.0',
  });
}

export function trackSignIn(params: Omit<SignInParams, 'event_version'>): void {
  analytics.track('sign_in', {
    ...params,
    event_version: '1.0',
  });
}

export function trackSignOut(): void {
  analytics.track('sign_out', {
    event_version: '1.0',
  });
  analytics.reset();
}
```

### Job Events

```typescript
// lib/analytics/events/job.ts
import { analytics } from '../index';
import type {
  JobEventParams,
  JobStepCompletedParams,
  JobCompletedParams,
  JobAbandonedParams,
} from '../types';

export function trackJobDiscovered(
  params: Omit<JobEventParams & { discovery_source: string }, 'event_version'>
): void {
  analytics.track('job_discovered', {
    ...params,
    event_version: '1.0',
  });
}

export function trackJobActivated(
  params: Omit<JobEventParams & { time_to_activate_ms: number }, 'event_version'>
): void {
  analytics.track('job_activated', {
    ...params,
    event_version: '1.0',
  });
}

export function trackJobStepCompleted(
  params: Omit<JobStepCompletedParams, 'event_version'>
): void {
  analytics.track('job_step_completed', {
    ...params,
    event_version: '1.0',
  });
}

export function trackJobCompleted(
  params: Omit<JobCompletedParams, 'event_version'>
): void {
  analytics.track('job_completed', {
    ...params,
    event_version: '1.0',
  });
}

export function trackJobAbandoned(
  params: Omit<JobAbandonedParams, 'event_version'>
): void {
  analytics.track('job_abandoned', {
    ...params,
    event_version: '1.0',
  });
}
```

---

## React Integration

### Analytics Provider

```typescript
// lib/analytics/react/AnalyticsProvider.tsx
'use client';

import { createContext, useContext, useEffect, ReactNode } from 'react';
import { analytics } from '../index';

const AnalyticsContext = createContext<typeof analytics | null>(null);

interface AnalyticsProviderProps {
  children: ReactNode;
}

export function AnalyticsProvider({ children }: AnalyticsProviderProps) {
  useEffect(() => {
    analytics.init();
  }, []);

  return (
    <AnalyticsContext.Provider value={analytics}>
      {children}
    </AnalyticsContext.Provider>
  );
}

export function useAnalytics() {
  const context = useContext(AnalyticsContext);
  if (!context) {
    throw new Error('useAnalytics must be used within AnalyticsProvider');
  }
  return context;
}
```

### Page View Hook (Next.js App Router)

```typescript
// lib/analytics/react/usePageView.ts
'use client';

import { useEffect } from 'react';
import { usePathname, useSearchParams } from 'next/navigation';
import { analytics } from '../index';

export function usePageView() {
  const pathname = usePathname();
  const searchParams = useSearchParams();

  useEffect(() => {
    const url = pathname + (searchParams?.toString() ? `?${searchParams}` : '');
    const pageName = getPageName(pathname);

    analytics.page(pageName, url);
  }, [pathname, searchParams]);
}

function getPageName(pathname: string): string {
  if (pathname === '/') return 'Home';

  return pathname
    .split('/')
    .filter(Boolean)
    .map(segment => segment.charAt(0).toUpperCase() + segment.slice(1))
    .join(' - ');
}
```

---

## UTM Attribution

```typescript
// lib/analytics/utils/utm.ts
const UTM_PARAMS = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content'] as const;
const UTM_STORAGE_KEY = 'first_touch_utm';
const UTM_EXPIRY_DAYS = 30;

export interface UTMParams {
  utm_source?: string;
  utm_medium?: string;
  utm_campaign?: string;
  utm_term?: string;
  utm_content?: string;
  captured_at?: string;
}

export function captureUTM(): UTMParams | null {
  if (typeof window === 'undefined') return null;

  const params = new URLSearchParams(window.location.search);
  const utm: UTMParams = {};

  UTM_PARAMS.forEach(param => {
    const value = params.get(param);
    if (value) {
      utm[param] = value;
    }
  });

  if (Object.keys(utm).length === 0) return null;

  utm.captured_at = new Date().toISOString();
  return utm;
}

export function getStoredUTM(): UTMParams | null {
  if (typeof window === 'undefined') return null;

  const stored = localStorage.getItem(UTM_STORAGE_KEY);
  if (!stored) return null;

  try {
    const utm = JSON.parse(stored) as UTMParams;

    // Check expiry
    if (utm.captured_at) {
      const capturedDate = new Date(utm.captured_at);
      const expiryDate = new Date(capturedDate.getTime() + UTM_EXPIRY_DAYS * 24 * 60 * 60 * 1000);
      if (new Date() > expiryDate) {
        localStorage.removeItem(UTM_STORAGE_KEY);
        return null;
      }
    }

    return utm;
  } catch {
    return null;
  }
}

export function saveFirstTouchUTM(): void {
  if (typeof window === 'undefined') return;

  // Only save if no existing UTM (first touch)
  if (getStoredUTM()) return;

  const utm = captureUTM();
  if (utm) {
    localStorage.setItem(UTM_STORAGE_KEY, JSON.stringify(utm));
  }
}
```

---

## Debug Mode

```typescript
// lib/analytics/utils/debug.ts
import { analyticsConfig } from '../config';

export function debugLog(category: string, message: string, data?: unknown): void {
  if (!analyticsConfig.debug) return;

  const timestamp = new Date().toISOString();
  const prefix = `[Analytics:${category}]`;

  if (data) {
    console.log(`${timestamp} ${prefix} ${message}`, data);
  } else {
    console.log(`${timestamp} ${prefix} ${message}`);
  }
}

export function createDebugPanel(): void {
  if (!analyticsConfig.debug || typeof window === 'undefined') return;

  // Create floating debug panel
  const panel = document.createElement('div');
  panel.id = 'analytics-debug-panel';
  panel.style.cssText = `
    position: fixed;
    bottom: 20px;
    right: 20px;
    width: 300px;
    max-height: 400px;
    background: #1a1a1a;
    color: #fff;
    font-family: monospace;
    font-size: 12px;
    padding: 10px;
    border-radius: 8px;
    overflow-y: auto;
    z-index: 99999;
    box-shadow: 0 4px 20px rgba(0,0,0,0.3);
  `;

  const header = document.createElement('div');
  header.innerHTML = '<strong>Analytics Debug</strong>';
  header.style.marginBottom = '10px';
  panel.appendChild(header);

  document.body.appendChild(panel);
}

export function logToDebugPanel(event: string, params: unknown): void {
  if (!analyticsConfig.debug || typeof window === 'undefined') return;

  const panel = document.getElementById('analytics-debug-panel');
  if (!panel) return;

  const entry = document.createElement('div');
  entry.style.cssText = `
    padding: 5px;
    margin: 5px 0;
    background: #333;
    border-radius: 4px;
    border-left: 3px solid #4CAF50;
  `;
  entry.innerHTML = `
    <strong>${event}</strong>
    <pre style="margin: 5px 0 0; font-size: 10px; overflow-x: auto;">
      ${JSON.stringify(params, null, 2)}
    </pre>
  `;

  panel.appendChild(entry);
  panel.scrollTop = panel.scrollHeight;
}
```

---

## Installation

### Dependencies

```bash
# Required
npm install mixpanel-browser @amplitude/analytics-browser

# Types
npm install -D @types/mixpanel-browser
```

### Next.js App Router Setup

```typescript
// app/layout.tsx
import { AnalyticsProvider } from '@/lib/analytics/react/AnalyticsProvider';

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html>
      <body>
        <AnalyticsProvider>
          {children}
        </AnalyticsProvider>
      </body>
    </html>
  );
}
```

---

## Related Skills

- `analytics-methodology` — AJTBD + Unit Economics framework
- `references/events.md` — Event naming conventions and taxonomy
- `typescript-patterns` — TypeScript best practices
