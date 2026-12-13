---
name: research-methodology
description: Use when doing market, tech or product research, generating segment hypotheses or selecting segments ("исследуй рынок", "гипотезы сегментов", "which segment first"). SWOT, Porter, TAM/SAM/SOM, counter-evidence, bias audit. NOT for running interviews (use ajtbd-methodology).
---

# Research Methodology

Structured research process, framework application guidance, and source evaluation. For output templates, use `doc-templates` skill.

## Discovery Phase (MANDATORY)

Never start research without completing discovery — skipping this leads to unfocused collection and wasted effort.

| Question | Purpose | Example |
|----------|---------|---------|
| What specific question to answer? | Focus | "Should we build auth in-house or use Auth0?" |
| What decision will this inform? | Context | "Architecture decision for Q2 sprint" |
| How broad/deep? | Scope | "Deep on top 3 providers, broad on market" |
| What do you already know? | Starting point | "We've used Firebase Auth before" |
| What format do you need? | Deliverable | "Comparison matrix with recommendation" |

**Scope dimensions**: Geographic, Industry segment, Time period, Depth level (survey vs. deep-dive)

## Research Process

| Phase | Actions |
|-------|---------|
| **Discovery** | Ask questions, define success criteria, identify frameworks |
| **Collection** | WebSearch/WebFetch, official sources first, cross-reference |
| **Analysis** | Organize by theme, apply frameworks, identify patterns |
| **Synthesis** | Answer questions, provide recommendations, note limitations |

Raw data without interpretation is not research — it is a link dump; analysis is where the value is.

## Framework Selection

Choosing the right framework determines whether your research produces actionable insight or just organized information.

### Decision Criteria

| Signal in the Research Question | Best Framework | Why |
|--------------------------------|----------------|-----|
| "How big is the market?" / "Is this worth pursuing?" | **TAM/SAM/SOM** | Quantifies opportunity size and realistic capture |
| "Who are we competing with?" / "How do we differentiate?" | **Competitive Analysis** | Maps landscape and identifies positioning gaps |
| "Is this industry attractive?" / "What forces shape profitability?" | **Porter's Five Forces** | Reveals structural dynamics beyond individual competitors |
| "What are our strengths/weaknesses?" / "Where should we invest?" | **SWOT** | Connects internal capabilities to external conditions |
| "What do users actually need?" / "Why do they switch?" | **JTBD (Four Forces)** | Uncovers motivation and switching dynamics |
| "Which technology should we adopt?" / "Is this mature enough?" | **Technology Radar** | Categorizes readiness and risk level |

### When to Combine Frameworks

Most real research questions benefit from 2-3 frameworks applied together. The key is sequencing them so each builds on the previous.

**Market entry research**: TAM/SAM/SOM (is the opportunity real?) then Porter's (is the industry structurally attractive?) then Competitive Analysis (who's already there?)

**Product strategy research**: JTBD (what do users need?) then SWOT (can we deliver it?) then Competitive Analysis (how do others solve it?)

**Technology decision**: Technology Radar (maturity assessment) then SWOT (our team's capability fit) then a focused comparison matrix

Avoid applying all frameworks to every question — three frameworks applied with depth beat six applied superficially.

### Typical Agent-to-Framework Usage

Each research agent loads `research-methodology` and typically applies these frameworks based on its focus:

| Agent | Typical Frameworks | Loaded Skills |
|-------|-------------------|---------------|
| `researcher` | TAM/SAM/SOM, Competitive Analysis, Porter's, Technology Radar, Comparison Matrix, SWOT, JTBD (Four Forces) — chosen per `--type` (market / tech / product) and the research question | research-methodology, cognitive-bias-detector; product research adds ajtbd-methodology via an in-prompt Read line from `/research` |

Agents select frameworks based on the research question, not rigidly by this table. The framework selection decision tree above guides the choice. When `/research` dispatches agents in parallel, cross-framework contradictions are resolved during aggregation (see `references/workflow.md`, Phase 3, Conflict Resolution Rules).

## Framework Application Guide

### SWOT Analysis — Depth Guide

SWOT appears simple but most analyses produce vague quadrants that don't inform decisions. The difference between useful and useless SWOT is specificity and the cross-quadrant implications.

**How to do it well:**
- Each factor needs concrete evidence, not just assertions. "Strong brand" is vague. "87% unaided brand recall in target segment (Source: Q3 survey)" is actionable.
- Strengths and Weaknesses are internal — things you control. Opportunities and Threats are external — things happening regardless of you.
- The real value is in the cross-quadrant strategy matrix (Leverage, Defend, Improve, Avoid). If you skip this, you've just made a list.

**Example — SaaS project management tool:**
- Strength: "Sub-200ms API response time (vs. competitor average 800ms)" — not just "fast product"
- Weakness: "No mobile app; 40% of target users work from phones (usage analytics)" — not just "missing features"
- Opportunity: "Remote work adoption grew 35% YoY; project management tool spend up $2.1B" — tied to data
- Threat: "Notion launching PM features Q2 — 30M existing users as instant distribution" — specific and timed

**Common pitfall:** Listing "good team" as a strength. Every company thinks their team is good. What specifically can your team do that competitors can't? "Three engineers with prior experience building real-time collaboration at Google Docs scale" is a strength.

### Porter's Five Forces — Depth Guide

Porter's tells you whether an industry is structurally profitable, not whether a specific company will succeed. Apply it to the industry, not your company.

**How to do it well:**
- Rate each force High/Medium/Low, but always explain the rating with 2-3 supporting data points.
- Focus on which forces are most impactful — rarely are all five equally important. In SaaS, buyer power and competitive rivalry often dominate. In hardware, supplier power may be critical.
- Look for forces that are changing, not just their current state. A low threat of new entrants today might be high next year if a key patent expires.

**Example — Cloud infrastructure market:**
- Competitive Rivalry (HIGH): Three players hold 65% market share (AWS 32%, Azure 22%, GCP 11%). Price wars are common — AWS cut prices 107 times since launch. But switching costs keep churn low.
- New Entrants (LOW): Building data centers requires $1B+ capex. But edge computing could lower barriers — watch Cloudflare, Fastly.
- Supplier Power (MEDIUM): Chip suppliers (NVIDIA, AMD) gaining leverage as AI demand spikes. Custom silicon (AWS Graviton) is a strategic counter-move.

**Common pitfall:** Confusing Porter's with competitive analysis. Porter's analyzes the *structure* of an industry (all five forces together). If you only analyze rivals, you've done competitive analysis, not Porter's.

### JTBD / Four Forces — Depth Guide

JTBD reveals why people switch solutions, not just what features they want. The Four Forces model (Push, Pull, Anxiety, Habit) captures the full switching calculus.

**How to do it well:**
- Write job statements in the canonical format: "When [situation], I want to [motivation], so that [outcome]." The situation trigger matters — it's what makes the job urgent.
- For each competitive alternative, include "do nothing" and "cobble together a manual workaround." These are often the real competitors, not other products.
- Anxiety and Habit are the invisible forces that kill adoption even when Push and Pull are strong. Always investigate them.

**Example — Expense reporting tool:**
- Job: "When I return from a business trip, I want to submit expenses before I forget receipt details, so that I get reimbursed quickly and don't lose money."
- Push: Current tool requires desktop access, manual receipt entry, 15 min per report
- Pull: Mobile photo capture, auto-categorization, 2-min submission
- Anxiety: "Will my manager think I'm gaming the system with AI categorization?" / "What if it misreads a receipt amount?"
- Habit: "I've used Excel templates for 5 years — I know exactly where everything goes"

**Common pitfall:** Writing aspirational job statements instead of observed ones. "I want to be more productive" is not a job — it's a marketing tagline. Real jobs are situational and specific.

### Market Sizing (TAM/SAM/SOM) — Depth Guide

Market sizing is only useful when the assumptions are transparent. A $50B TAM means nothing without explaining how you got there and what you filtered out.

**How to do it well:**
- Always calculate both top-down (industry reports, total spend data) and bottom-up (unit economics multiplied by addressable customers). If they diverge by more than 3x, investigate why.
- SAM filters should be specific and defensible: geographic reach, segment focus, pricing tier, channel constraints. Each filter should have a clear rationale.
- SOM is the hardest and most important number. Base it on comparable company trajectories, not optimistic projections. A new entrant rarely captures more than 1-5% of SAM in year 1.

**Example — B2B analytics dashboard tool:**
- TAM (top-down): Global BI market $27.4B (Gartner 2024). TAM (bottom-up): 2.1M companies with 50-500 employees globally, average analytics spend $12K/year = $25.2B. Convergence is good.
- SAM: English-speaking markets only (-60%), companies using cloud infrastructure (-40%), willingness to pay $200+/mo (-50%) = ~$2.5B
- SOM Year 1: Comparable startups (Metabase, Redash early stage) captured 0.3-0.8% of their SAM in year 1. Conservative SOM = $7.5M.

**Common pitfall:** Using TAM to justify a business case. Investors and decision-makers care about SOM — the realistic number. Leading with "it's a $50B market" without showing a credible path to capturing even 0.1% signals weak analysis.

### Technology Radar — When to Use

Apply Technology Radar when evaluating multiple technologies against each other, or when deciding adoption timing. The four rings (Adopt, Trial, Assess, Hold) communicate both recommendation and confidence level.

**Decision criteria for ring placement:**
- **Adopt**: Production-proven, team has experience, community support is strong, low risk
- **Trial**: Promising for specific use case, worth a time-boxed pilot, some unknowns remain
- **Assess**: Interesting but unproven at your scale, monitor for 6-12 months
- **Hold**: Known issues, better alternatives exist, or high migration cost for marginal benefit

## Source Evaluation

### Credibility Criteria

| Factor | High Credibility | Low Credibility |
|--------|-----------------|-----------------|
| Recency | < 12 months | > 2 years |
| Author | Named expert with track record | Anonymous or unknown |
| Citations | Links primary sources | No references |
| Bias | Acknowledges limitations | One-sided advocacy |
| Methodology | Explains how data was collected | Just presents conclusions |

### Source Hierarchy

1. **Primary**: Official docs, direct data, interviews, SEC filings
2. **Academic**: Peer-reviewed papers, university research
3. **Industry**: Gartner, Forrester, McKinsey (check date, watch for vendor sponsorship)
4. **Journalism**: TechCrunch, Ars Technica, The Information (distinguish reporting from opinion)
5. **Community**: Stack Overflow, GitHub, Reddit (verify claims independently)

**Watch for:** Industry reports sponsored by vendors in the space they analyze (Gartner Magic Quadrant participants pay to be included). Note sponsorship when citing.

### Freshness Requirements

| Topic | Max Age | Why |
|-------|---------|-----|
| JavaScript/AI ecosystem | 6 months | Rapid evolution, frequent breaking changes |
| Security practices | 6 months | New vulnerabilities emerge constantly |
| Market data | 12 months | Market conditions shift with economic cycles |
| Architectural patterns | 24 months | Foundational patterns evolve slowly |
| Academic research | 36 months | Peer review process is slow; findings remain valid longer |

## Synthesis Methodology

Synthesis is where research becomes decision-useful. Raw findings from multiple frameworks need to be woven into a coherent narrative.

### Triangulation

Cross-reference findings from different frameworks and sources. When three independent approaches point to the same conclusion, confidence is high. When they diverge, investigate why — the divergence itself is often the most valuable finding.

**Example:** If JTBD shows users want simplicity, but competitive analysis shows the market trending toward feature-rich platforms, that tension reveals a potential positioning opportunity (or a warning about swimming against the tide).

### Confidence Levels

Assign confidence to each finding based on evidence quality:

| Level | Criteria | How to Present |
|-------|----------|----------------|
| **High** | 3+ independent sources agree, quantitative data available | State as finding |
| **Medium** | 2 sources agree, or 1 strong source with logical support | State with caveat |
| **Low** | Single source, or sources conflict | Present as hypothesis, flag for further research |

Gate connection: the evaluator (discovery lens) requires all key findings to carry evidence; single-source or conflicting findings must be labeled as hypotheses in Limitations.

### The "So What" Test

Every finding must answer: "So what should we do about this?" If a finding doesn't connect to a decision or action, either dig deeper to find the implication or cut it. Research that informs no decision is trivia.

### Structuring Recommendations

Order recommendations by: (1) confidence level, (2) impact, (3) effort required. Lead with high-confidence, high-impact items. Flag low-confidence recommendations as "worth investigating further" rather than definitive.

## Common Pitfalls

| Pitfall | What Goes Wrong | How to Avoid It |
|---------|-----------------|-----------------|
| Confirmation bias | Seeking only supporting evidence | Dedicate 20% of collection time to finding contradictions |
| Recency bias | Overweighting newest information | Check 3-5 year trends, not just latest quarter |
| Authority bias | Accepting expert claims without verification | Cross-reference even reputable sources against primary data |
| Scope creep | Research expanding beyond original question | Write the research question on a sticky note; return to it hourly |
| Analysis paralysis | Collecting endlessly, never concluding | Set a time box before starting; imperfect conclusions beat none |
| Missing "so what" | Data without actionable insights | Write recommendations first, then check if findings support them |
| Framework tourism | Applying every framework regardless of fit | Pick 2-3 frameworks max based on the decision criteria table above |
| Premature certainty | Treating early findings as conclusions | Use confidence levels; revisit initial hypotheses after full collection |

## Research Types Quick Reference

| Type | Focus | Key Questions | Primary Frameworks |
|------|-------|---------------|-------------------|
| **Market** | Size, competitors, trends | Who are players? What's growth? Where are gaps? | TAM/SAM/SOM + Porter's + Competitive |
| **Technical** | Comparison, trade-offs, maturity | What problem? What trade-offs? Learning curve? | Tech Radar + SWOT |
| **Product** | User needs, validation, positioning | What jobs? How solved today? What's missing? | JTBD + Competitive + SWOT |

## Quality Checklist

Before delivering:

- [ ] All discovery questions answered
- [ ] Sources cited with dates
- [ ] Multiple sources cross-referenced (minimum 3 for key claims)
- [ ] Findings supported by specific evidence, not assertions
- [ ] Opinions labeled as opinions
- [ ] Confidence levels assigned to major findings
- [ ] Recommendations are actionable and ordered by confidence/impact
- [ ] Limitations and gaps acknowledged explicitly
- [ ] Key findings summarized upfront (executive summary)
- [ ] The "so what" test passes for every finding

## Output Standards

1. **Be objective** — Evidence over opinions; label speculation clearly
2. **Be current** — Sources < 12 months for market data; note dates always
3. **Be specific** — "Revenue grew 23% YoY" not "revenue grew significantly"
4. **Be actionable** — Every section should connect to a decision
5. **Be honest** — Acknowledge unknowns; state confidence levels; flag weak evidence


## Reference Files (progressive disclosure)

MANDATORY ROUTING: before executing a task in this domain, use the Read tool on the matching references/ file below — the hub overview alone is NOT sufficient for execution. Do not preload files the task does not need.

| File | When to read |
|------|--------------|
| `references/workflow.md` | Pipeline phases, breakthrough analysis, counter-evidence, bias audit |
| `references/segment-hypotheses.md` | AJTBD hypothesis generation (web research + self-interviews) |
| `references/segment-selection.md` | B2C/B2B segment selection, TAM/SAM/SOM |
