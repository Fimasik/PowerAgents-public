# Meta Ads Specifications

Platform-specific specs for generating import-ready Meta advertising campaigns.

## Campaign Hierarchy

```
Account
└── Campaign (1 objective)
    └── Ad Set (audiences, placements, budget)
        └── Ad (creative)
```

## Campaign Objectives (2025-2026)

| Goal | Objective | Optimization |
|------|-----------|--------------|
| Brand awareness | Awareness | Reach, Brand Awareness |
| Traffic | Traffic | Link Clicks, Landing Page Views |
| Engagement | Engagement | Post Engagement, Video Views |
| Leads | Leads | Lead Generation, Conversions |
| Sales | Sales | Conversions, Catalog Sales |
| App installs | App Promotion | App Installs, App Events |

**Default recommendation**: Use **Advantage+ campaigns** for Conversions objective (Meta's AI handles optimization).

## Audience JSON Format

### Interest-Based Targeting

```json
{
  "name": "[Segment] - Interests",
  "targeting": {
    "geo_locations": {
      "countries": ["US"],
      "location_types": ["home", "recent"]
    },
    "age_min": 25,
    "age_max": 54,
    "genders": [0],
    "flexible_spec": [
      {
        "interests": [
          {"id": "6003139266461", "name": "Shopping"},
          {"id": "6003384248805", "name": "Gift giving"}
        ]
      }
    ],
    "exclusions": {
      "custom_audiences": []
    }
  }
}
```

### Lookalike Audience

```json
{
  "name": "[Segment] - Lookalike 1%",
  "subtype": "LOOKALIKE",
  "lookalike_spec": {
    "origin": [{"id": "[SOURCE_AUDIENCE_ID]", "name": "Purchasers"}],
    "country": "US",
    "ratio": 0.01
  }
}
```

### Custom Audience (Retargeting)

```json
{
  "name": "[Segment] - Website Visitors 30d",
  "subtype": "CUSTOM",
  "customer_file_source": "USER_PROVIDED_ONLY",
  "rule": {
    "inclusions": {
      "operator": "or",
      "rules": [
        {
          "event_sources": [{"id": "[PIXEL_ID]", "type": "pixel"}],
          "retention_seconds": 2592000,
          "filter": {"operator": "and", "filters": []}
        }
      ]
    }
  }
}
```

## Bulk Upload CSV Format (Copy/Paste Ready)

**IMPORTANT**: Column names differ from Ads Manager UI. Use these EXACT headers:

### Required Columns for Bulk Upload

```csv
Campaign Name,Campaign Status,Ad Set Name,Ad Set Status,Ad Name,Body,Title,Link,Call To Action,Image Hash
```

| UI Label | CSV Column Name | Notes |
|----------|-----------------|-------|
| Campaign Name | `Campaign Name` | Required |
| Campaign Status | `Campaign Status` | ACTIVE or PAUSED |
| Ad Set Name | `Ad Set Name` | Required |
| Daily Budget | `Daily Budget` | In account currency |
| Ad Name | `Ad Name` | Required |
| **Primary Text** | `Body` | **NOT "Primary Text"!** |
| **Headline** | `Title` | **NOT "Headline"!** |
| Destination URL | `Link` | Full URL with UTM |
| Link Description | `Caption` | Below headline |
| CTA Button | `Call To Action` | LEARN_MORE, SHOP_NOW, etc. |
| Image | `Image Hash` | Or `Image File Name` for new uploads |

### Copy/Paste Template (Single Image Ad)

```csv
Campaign Name,Campaign Status,Ad Set Name,Daily Budget,Ad Name,Body,Title,Link,Caption,Call To Action,Image Hash
PlumlyApp - Conversions - 2026-01,ACTIVE,Gift Lovers - Interests,700,Pain Angle - v1,"Stop guessing what to gift. Plumly shows you exactly what they want. Try free today.",Know What to Gift,https://plumly.now?utm_source=meta&utm_medium=paid&utm_campaign=conversions_2026-01,Free forever,LEARN_MORE,[YOUR_IMAGE_HASH]
```

### Multiple Ads Template

```csv
Campaign Name,Campaign Status,Ad Set Name,Daily Budget,Ad Name,Body,Title,Link,Caption,Call To Action
PlumlyApp - Conversions - 2026-01,ACTIVE,Gift Lovers - Interests,700,Pain - v1,"Tired of gift-giving stress? Get personalized suggestions in 2 minutes.",End Gift Stress,https://plumly.now?utm_source=meta&utm_medium=paid,Try free,LEARN_MORE
PlumlyApp - Conversions - 2026-01,ACTIVE,Gift Lovers - Interests,700,Aspiration - v1,"Give gifts they'll actually love. AI-powered recommendations based on their interests.",Perfect Gifts Every Time,https://plumly.now?utm_source=meta&utm_medium=paid,Try free,LEARN_MORE
PlumlyApp - Conversions - 2026-01,ACTIVE,Gift Lovers - Interests,700,Reassurance - v1,"Join 10k+ happy users. No more awkward gift moments. Free forever, no card needed.",Trusted by 10k+ Users,https://plumly.now?utm_source=meta&utm_medium=paid,Free to try,LEARN_MORE
```

### Call To Action Options (exact values)

| CTA | Value for CSV |
|-----|---------------|
| Learn More | `LEARN_MORE` |
| Shop Now | `SHOP_NOW` |
| Sign Up | `SIGN_UP` |
| Download | `DOWNLOAD` |
| Get Offer | `GET_OFFER` |
| Book Now | `BOOK_NOW` |
| Contact Us | `CONTACT_US` |
| Watch More | `WATCH_MORE` |

---

## Ad Creative Specifications

### Image Ads

| Placement | Aspect Ratio | Resolution | File Size |
|-----------|--------------|------------|-----------|
| Feed | 1:1 | 1080x1080 | < 30MB |
| Stories | 9:16 | 1080x1920 | < 30MB |
| Right Column | 1.91:1 | 1200x628 | < 30MB |

**Safe zones**: Keep text/logos within 80% of image area.

### Video Ads

| Placement | Aspect Ratio | Duration | File Size |
|-----------|--------------|----------|-----------|
| Feed | 1:1 or 4:5 | 15-60s | < 4GB |
| Stories | 9:16 | 15s max | < 4GB |
| In-Stream | 16:9 | 5-15s | < 4GB |

**Captions required**: 85% of users watch without sound.

### Text Limits

| Element | Character Limit | Best Practice |
|---------|-----------------|---------------|
| Primary Text | 125 | Hook in first 3 words |
| Headline | 40 | Clear benefit |
| Description | 30 | CTA or urgency |
| Link Description | 30 | Reinforce headline |

### Call-to-Action Options

| CTA | Best For |
|-----|----------|
| Learn More | Awareness, Traffic |
| Shop Now | E-commerce |
| Sign Up | Lead gen, Apps |
| Get Offer | Promotions |
| Download | Apps |
| Book Now | Services |

## Campaign Structure Template

### Awareness Campaign

```yaml
campaign:
  name: "[Product] - Awareness - [Date]"
  objective: OUTCOME_AWARENESS
  special_ad_categories: []

ad_sets:
  - name: "Broad - Interests"
    optimization_goal: REACH
    billing_event: IMPRESSIONS
    bid_strategy: LOWEST_COST_WITHOUT_CAP
    daily_budget: 1000  # cents
    targeting: # Interest audience JSON
    placements:
      - facebook_feed
      - instagram_feed
      - instagram_stories

  - name: "Lookalike 1%"
    optimization_goal: REACH
    # ... similar structure
```

### Conversion Campaign

```yaml
campaign:
  name: "[Product] - Conversions - [Date]"
  objective: OUTCOME_SALES

ad_sets:
  - name: "Advantage+ Shopping"
    optimization_goal: OFFSITE_CONVERSIONS
    promoted_object:
      pixel_id: "[PIXEL_ID]"
      custom_event_type: PURCHASE
    bid_strategy: LOWEST_COST_WITHOUT_CAP
    daily_budget: 2000  # cents
    targeting:
      geo_locations:
        countries: ["US"]
      # Let Advantage+ handle rest
```

## Ad Template

```yaml
ad:
  name: "[Angle] - [Format] - v[Version]"
  creative:
    object_story_spec:
      page_id: "[PAGE_ID]"
      link_data:
        link: "https://example.com?utm_source=meta&utm_medium=paid&utm_campaign=[campaign]"
        message: "[Primary text - 125 char max]"
        name: "[Headline - 40 char max]"
        description: "[Description - 30 char max]"
        call_to_action:
          type: "LEARN_MORE"
        image_hash: "[IMAGE_HASH]"
```

## Naming Conventions

```
Campaign: [Product] - [Objective] - [YYYY-MM]
Ad Set:   [Audience Type] - [Targeting Detail]
Ad:       [Angle] - [Format] - v[#]

Examples:
- Campaign: PlumlyApp - Conversions - 2026-01
- Ad Set:   LAL1% - Purchasers
- Ad:       Pain - Image - v1
```

## Automation Rules (Meta Rules)

### Pause underperformers

```json
{
  "name": "Pause Low CTR",
  "execution_type": "PAUSE",
  "filters": [
    {"field": "impressions", "operator": "GREATER_THAN", "value": 1000},
    {"field": "ctr", "operator": "LESS_THAN", "value": 0.005}
  ],
  "schedule_spec": {"schedule_type": "DAILY"}
}
```

### Scale winners

```json
{
  "name": "Increase Budget High ROAS",
  "execution_type": "CHANGE_BUDGET",
  "filters": [
    {"field": "purchase_roas", "operator": "GREATER_THAN", "value": 2},
    {"field": "spend", "operator": "GREATER_THAN", "value": 50}
  ],
  "execution_options": {"change_spec": {"amount": 0.2, "change_type": "PERCENTAGE"}}
}
```

## UTM Parameters

Standard format for attribution:

```
?utm_source=meta
&utm_medium=paid
&utm_campaign=[campaign_name]
&utm_content=[ad_set_name]_[ad_name]
&utm_term=[targeting_description]
```

## Checklist Before Export

- [ ] Pixel ID configured for conversion tracking
- [ ] Custom conversions defined (if needed)
- [ ] Audiences created or specs ready
- [ ] Creative assets meet size requirements
- [ ] UTM parameters include all tracking
- [ ] Budget in cents (Meta API format)
- [ ] Naming follows conventions
