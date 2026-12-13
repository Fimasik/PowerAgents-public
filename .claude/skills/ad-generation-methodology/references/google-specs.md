# Google Ads Specifications

Platform-specific specs for generating import-ready Google advertising campaigns.

## Campaign Types (2025-2026)

| Type | Best For | Targeting |
|------|----------|-----------|
| **Performance Max** | Conversions (recommended) | Audience signals + automation |
| **Search** | Intent capture | Keywords |
| **Display** | Awareness, retargeting | Audiences, placements |
| **YouTube** | Video awareness | Audiences, topics |
| **Discovery** | Mid-funnel | Audiences |

**Default recommendation**: Performance Max for conversion goals, Search for specific intent keywords.

## Campaign Hierarchy

```
Account
└── Campaign (type, budget, locations)
    └── Ad Group (keywords or asset groups)
        └── Ads (RSAs or assets)
```

## Google Ads Editor CSV Format (Copy/Paste Ready)

**IMPORTANT**: Use these EXACT column headers for Google Ads Editor import.

### Keywords CSV (Copy/Paste Ready)

```csv
Campaign,Ad Group,Keyword,Match Type,Max CPC,Keyword Status
PlumlyApp - Search - 2026-01,Gift Ideas,gift ideas for parents,Broad,1.50,Active
PlumlyApp - Search - 2026-01,Gift Ideas,best gift app,Phrase,1.75,Active
PlumlyApp - Search - 2026-01,Gift Ideas,wishlist app,Exact,2.00,Active
PlumlyApp - Search - 2026-01,Gift Ideas,gift recommendations,Broad,1.50,Active
PlumlyApp - Search - 2026-01,Gift Ideas,what to gift,Broad,1.25,Active
```

| Column | Required | Notes |
|--------|----------|-------|
| `Campaign` | Yes | Must match existing campaign |
| `Ad Group` | Yes | Must match existing ad group |
| `Keyword` | Yes | The search term |
| `Match Type` | Yes | `Broad`, `Phrase`, or `Exact` |
| `Max CPC` | No | In dollars (e.g., 1.50) |
| `Keyword Status` | No | `Active` or `Paused` |

### Negative Keywords CSV (Copy/Paste Ready)

```csv
Campaign,Ad Group,Keyword,Match Type
PlumlyApp - Search - 2026-01,,free,Broad
PlumlyApp - Search - 2026-01,,cheap,Broad
PlumlyApp - Search - 2026-01,,diy,Broad
PlumlyApp - Search - 2026-01,,tutorial,Broad
PlumlyApp - Search - 2026-01,,jobs,Exact
PlumlyApp - Search - 2026-01,,careers,Exact
PlumlyApp - Search - 2026-01,,salary,Exact
PlumlyApp - Search - 2026-01,,download free,Phrase
```

**Note**: Leave `Ad Group` empty for campaign-level negatives.

### Match Types

| Type | Syntax | Reach | Intent |
|------|--------|-------|--------|
| Broad | keyword | Widest | Low |
| Phrase | "keyword" | Medium | Medium |
| Exact | [keyword] | Narrow | High |

**2025-2026 trend**: Broad match + Smart Bidding is increasingly effective.

### Negative Keywords CSV

```csv
Campaign,Ad Group,Keyword,Match Type
[Campaign Name],[Ad Group or empty for campaign-level],[keyword],[Broad/Phrase/Exact]
```

**Common negatives by category**:

```csv
Campaign,Ad Group,Keyword,Match Type
PlumlyApp - Search - 2026-01,,free,Broad
PlumlyApp - Search - 2026-01,,cheap,Broad
PlumlyApp - Search - 2026-01,,diy,Broad
PlumlyApp - Search - 2026-01,,tutorial,Broad
PlumlyApp - Search - 2026-01,,jobs,Exact
PlumlyApp - Search - 2026-01,,careers,Exact
```

## Responsive Search Ads (RSAs)

### Specifications

| Element | Count | Character Limit |
|---------|-------|-----------------|
| Headlines | 3-15 | 30 each |
| Descriptions | 2-4 | 90 each |
| Display Path | 2 | 15 each |
| Final URL | 1 | - |

**Best practice**: Provide 15 headlines, 4 descriptions for maximum testing.

### RSA CSV Format (Copy/Paste Ready)

**EXACT column headers for Google Ads Editor:**

```csv
Campaign,Ad Group,Ad Title,Ad Title 2,Ad Title 3,Ad Title 4,Ad Title 5,Ad Title 6,Ad Title 7,Ad Title 8,Ad Title 9,Ad Title 10,Ad Title 11,Ad Title 12,Ad Title 13,Ad Title 14,Ad Title 15,Ad Title 1 Position,Description Line 1,Description Line 2,Description Line 3,Description Line 4,Description Line 1 Position,Display Path 1,Display Path 2,Final URL,Ad Status
```

### RSA Copy/Paste Template

```csv
Campaign,Ad Group,Ad Title,Ad Title 2,Ad Title 3,Ad Title 4,Ad Title 5,Ad Title 6,Ad Title 7,Ad Title 8,Ad Title 9,Ad Title 10,Ad Title 11,Ad Title 12,Ad Title 13,Ad Title 14,Ad Title 15,Ad Title 1 Position,Description Line 1,Description Line 2,Description Line 3,Description Line 4,Description Line 1 Position,Display Path 1,Display Path 2,Final URL,Ad Status
PlumlyApp - Search - 2026-01,Gift Ideas,Plumly - Smart Gift Ideas,Stop Guessing on Gifts,Know What They Want,End Gift-Giving Stress,Find Perfect Gifts Fast,Gift Ideas They'll Love,No More Wrong Gifts,AI Gift Recommendations,Create Family Wishlists,Free Gift List App,Share Wishes Easily,Birthday Gift Ideas,Get Ideas in 2 Minutes,Personalized for Them,Coordinate Family Gifts,1,Stop guessing what to gift. Get personalized suggestions based on their interests.,Create wishlists and share with family. Everyone knows who's getting what.,Join 10k+ happy gift-givers. Know exactly what they want before you buy.,AI-powered gift recommendations that match their personality. Any occasion.,1,Gifts,Ideas,https://plumly.now?utm_source=google&utm_medium=cpc&utm_campaign=search_2026-01,Active
```

**Character Limits Verified** (above example):
- All Ad Titles: ≤30 characters
- All Description Lines: ≤90 characters

### RSA Column Reference

| Column | Max Length | Notes |
|--------|------------|-------|
| `Ad Title` | 30 chars | Required (headline 1) |
| `Ad Title 2`-`Ad Title 15` | 30 chars | Optional additional headlines |
| `Ad Title 1 Position` | 1, 2, or 3 | Pin headline 1 to position |
| `Description Line 1` | 90 chars | Required |
| `Description Line 2`-`4` | 90 chars | Optional |
| `Description Line 1 Position` | 1 or 2 | Pin description to position |
| `Display Path 1` | 15 chars | Shows in URL |
| `Display Path 2` | 15 chars | Shows in URL |
| `Final URL` | - | Landing page with UTM |

### RSA Human-Readable Template

```yaml
ad_group: "[Ad Group Name]"
final_url: "https://example.com?utm_source=google&utm_medium=cpc&utm_campaign=[campaign]"
display_path_1: "Gift"
display_path_2: "Ideas"

headlines:  # 30 char max each
  - text: "PlumlyApp - Smart Gift Ideas"   # Pin to position 1
    pin: 1
  - text: "Stop Guessing on Gifts"
  - text: "End Gift-Giving Stress"
  - text: "No More Wrong Gifts"
  - text: "Find the Perfect Gift"
  - text: "Gift Ideas They'll Love"
  - text: "Make Gift-Giving Easy"
  - text: "AI-Powered Suggestions"
  - text: "Personalized for Them"
  - text: "Get Ideas in 2 Minutes"
  - text: "Free Gift Suggestions"
  - text: "Know What They Want"
  - text: "Create Your Wishlist"
  - text: "Share With Family"
  - text: "Birthday Gift Ideas"

descriptions:  # 90 char max each
  - text: "Get personalized gift recommendations based on their interests. Works for any occasion."
    pin: 1
  - text: "Save hours of browsing. Our AI matches perfect gifts to their personality."
  - text: "Never give a forgettable gift again. Personalized ideas for every budget."
  - text: "Join 10k+ happy gift-givers. Find the perfect present today."
```

### Pinning Strategy

| Position | Content | Pin? |
|----------|---------|------|
| Headline 1 | Brand or main benefit | Yes |
| Headline 2 | Angle-specific | No (test) |
| Headline 3 | CTA or differentiator | No (test) |
| Description 1 | Primary value prop | Optional |
| Description 2 | Proof or secondary | No |

## Performance Max Campaign

### Asset Group Structure

```yaml
campaign:
  name: "[Product] - PMax - [Date]"
  type: PERFORMANCE_MAX
  bidding_strategy: MAXIMIZE_CONVERSIONS  # or TARGET_ROAS
  daily_budget: 2000  # cents

asset_groups:
  - name: "Core - [Segment]"
    final_url: "https://example.com"

    # Text assets
    headlines:  # 5-15, 30 char max
      - "PlumlyApp - Smart Gift Ideas"
      - "Find the Perfect Gift"
      - "Stop Guessing on Gifts"
      - "AI-Powered Gift Suggestions"
      - "Gift Ideas They'll Love"

    long_headlines:  # 1-5, 90 char max
      - "Discover AI-Powered Gift Recommendations That Match Their Personality Perfectly"

    descriptions:  # 2-5, 90 char max
      - "Get personalized gift recommendations based on their interests. Works for any occasion."
      - "Save hours of browsing. Our AI matches perfect gifts to their personality."

    business_name: "PlumlyApp"

    # Visual assets
    images:
      marketing_images:  # 1.91:1, min 600x314
        - "[IMAGE_URL_1]"
      square_marketing_images:  # 1:1, min 300x300
        - "[IMAGE_URL_2]"
      portrait_marketing_images:  # 4:5, min 480x600
        - "[IMAGE_URL_3]"
      logos:  # 1:1, min 128x128
        - "[LOGO_URL]"

    # Audience signals (not targeting, just hints)
    audience_signal:
      custom_audiences:
        - name: "Gift shoppers"
          keywords: ["gift ideas", "presents", "birthday gifts"]
      interests:
        - "Shopping"
        - "Gift giving"
        - "Holiday shopping"
```

### Audience Signals vs Targeting

**Important**: In Performance Max, audiences are **signals**, not restrictions. Google's AI uses them as starting points but will expand.

```yaml
audience_signals:
  # Strongest signals
  custom_audiences:
    - keywords: ["product category keywords"]
    - urls: ["competitor.com", "review-site.com"]

  # Medium signals
  your_data:
    - "All converters"
    - "Lookalike of purchasers"

  # Weaker signals (still useful)
  interests_and_demographics:
    - "In-market: Gifts"
    - "Affinity: Shoppers"
```

## Search Campaign Template

```yaml
campaign:
  name: "[Product] - Search - [Date]"
  type: SEARCH
  bidding_strategy: MAXIMIZE_CONVERSIONS
  daily_budget: 1500  # cents

  locations:
    - country: "US"
      bid_modifier: 1.0

  languages:
    - "en"

ad_groups:
  - name: "[Core Job] Keywords"
    default_cpc: 150  # cents
    keywords:
      - text: "gift ideas"
        match_type: BROAD
      - text: "gift recommendations"
        match_type: PHRASE
      - text: "[best gift app]"
        match_type: EXACT

    ads:
      - type: RESPONSIVE_SEARCH_AD
        headlines: [...]
        descriptions: [...]

negative_keywords:
  campaign_level:
    - text: "free"
      match_type: BROAD
    - text: "jobs"
      match_type: EXACT
```

## Naming Conventions

```
Campaign: [Product] - [Type] - [YYYY-MM]
Ad Group: [Theme/Job] - [Intent Level]
Ad:       (auto-named by Google)

Examples:
- Campaign: PlumlyApp - Search - 2026-01
- Ad Group: Gift Ideas - High Intent
```

## UTM Parameters

Standard format for attribution:

```
?utm_source=google
&utm_medium=cpc
&utm_campaign={campaign}
&utm_content={adgroup}
&utm_term={keyword}
```

**Note**: `{campaign}`, `{adgroup}`, `{keyword}` are Google's dynamic parameters.

## Conversion Tracking Setup

### Required for Performance Max

```yaml
conversion_actions:
  - name: "Purchase"
    category: PURCHASE
    value_settings:
      default_value: 50.00
      always_use_default: false
    attribution_model: DATA_DRIVEN  # Recommended 2025+

  - name: "Lead"
    category: LEAD
    value_settings:
      default_value: 10.00
      always_use_default: true
```

## Automation Rules

### Pause underperformers

```yaml
rule:
  name: "Pause Low Quality Score Keywords"
  condition:
    - field: quality_score
      operator: LESS_THAN
      value: 4
    - field: impressions
      operator: GREATER_THAN
      value: 500
  action: PAUSE
  schedule: DAILY
```

### Bid adjustments

```yaml
rule:
  name: "Reduce Bid High CPA"
  condition:
    - field: cost_per_conversion
      operator: GREATER_THAN
      value: 25.00
    - field: conversions
      operator: GREATER_THAN
      value: 5
  action:
    type: CHANGE_BID
    amount: -15%
  schedule: DAILY
```

## Checklist Before Export

- [ ] Conversion tracking configured
- [ ] Keywords formatted with correct match type syntax
- [ ] Negative keywords include brand protection terms
- [ ] RSAs have 10+ headlines, 4 descriptions
- [ ] Headlines pinned strategically (position 1 at minimum)
- [ ] PMax has all required asset types
- [ ] Audience signals configured (not empty)
- [ ] UTM parameters use dynamic variables
- [ ] Budget in cents (API format)
- [ ] Naming follows conventions
