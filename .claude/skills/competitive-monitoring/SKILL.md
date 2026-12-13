---
name: competitive-monitoring
description: Use when researching a competitor, running or reviewing a /watch analysis, or judging whether a finding is worth acting on ("разбери конкурента", "what are they doing"). Flows and AJTBD job cards from public sources, materiality, risk classes, source and ToS rules.
---

# Competitive Monitoring

Public competitor surfaces in, two decisions out: **where to move the product**
and **what to say in marketing**. Everything below exists to block the two
failure modes that kill competitive analysis — intelligence that routes
nowhere, and evidence that only confirms the course we were already on.

## The Iron Law: a finding is not an action

Every finding ends in **Fact → Impact → Act**. `Act` may be **"do nothing, log
it"** — that is a valid answer and the *default* one. A finding with no Act line
is not a finding, it is trivia. Platforms that stay a content library instead of
an operating system stop being used: the intelligence gets collected and routed
nowhere.

## 1. Scenario extraction: flow + job card

Two artifacts per competitor. They are not interchangeable and neither
substitutes for the other.

| Artifact | Nature | Built from | Decision it drives |
|----------|--------|------------|--------------------|
| **Flow** | Observation — the ordered steps a user actually walks | Onboarding, docs, help center, product tour, pricing page, customer stories | Product: where their path is shorter, cheaper or better-defended than ours |
| **Job card** | Inference — the job that flow closes, in AJTBD form | Derived FROM the flow and third-party evidence | Marketing: diffs against our segment file, feeds messaging |

**Flow rules**

- Ordered, observable steps only. "Signup → connect a source → first result" is
  a flow; "users love the onboarding" is an opinion.
- Note where the flow *ends* — the last step they support is a statement about
  the job boundary they chose.
- A step you could not observe is a gap, not a guess. Say "not observable".

**Job card rules** — use the Full Job Card format in `ajtbd-methodology`,
`references/job-graph-template.md`.

| Fill | Leave empty |
|------|-------------|
| Expected Result, Solution, Context, Trigger, Higher-Level Job | Importance, Frequency, Satisfaction, GAP, Priority score |
| Emotional drivers, Four Forces (each with its evidence line) | Supporting quotes from our own interviews |

Importance / Frequency / Satisfaction are measurements **of our users, from our
interviews**. Assigning them to a competitor's job is fabricating data — the
numbers look identical to real ones and silently poison every downstream
priority calculation. Every job card carries a confidence level instead.

**Four Forces asymmetry** — this is why third-party collection is mandatory:
Push and Pull are visible in the competitor's own marketing; **Anxiety and
Habit — the forces that actually block switching — never appear in their
copy.** They live in negative reviews, complaint threads and support forums.
Watching only the competitor's own site gives half of the switching picture.

## 2. Risk classes — all four, every run

A run that reports only the first class is a threat list, not an analysis.

| Class | The question it answers | What is lost if skipped |
|-------|-------------------------|-------------------------|
| **Threats to us** | What in their position or move makes ours worse? | The obvious one; nothing is lost, it is the one everyone writes |
| **Response risks** | What breaks if we DO the move we just proposed — cost, focus, positioning, existing users? | The analysis becomes a machine for catching up with someone else's roadmap |
| **Blind spots** | What did we not look at, and what would have to be true for that to matter? | Confident conclusions built on the sources that happened to be easy |
| **Data credibility** | Which claims are the competitor's own marketing, which are third-party, which are unverified? | Vendor copy gets promoted to fact and then to strategy |

Response risks and blind spots are the two that get dropped under time
pressure. They are the two that make the difference between analysis and a
newsletter.

**Source travels with the claim, not in a footer.** A date or a figure stated
without its source, sitting beside carefully hedged sentences, reads as the one
settled fact on the page — the hedging of its neighbours is what makes it look
certain. That asymmetry, not outright invention, is the usual route by which a
vendor's press release becomes "what we know". Attribute at the point of use:
if the source is the competitor itself, or a rival ranking them, say so in the
same sentence. A credibility table at the end does not undo a confident
sentence in the middle.

## 3. Materiality — what earns a Move entry

Not every diff is a finding, and not every finding is a move. Judgment goes
*before* output, never after: cheap comparison → materiality judgment → only
then a written entry.

**Materiality test** — a finding earns a Product or Marketing Move entry only if
it changes the answer to at least one of:

1. Does this change which job a user can close, or how well?
2. Does this change who they are selling to, or what they claim?
3. Does this change what it costs a user to switch — to them, or away?

Everything else is logged in the run-file's credibility section or dropped.
Navigation copy, footer changes, pricing-page reflows, a single job posting,
one Reddit comment: not material. Signal comes from a **cluster** — several
roles in one function in a quarter, several complaints about the same step —
never from one observation.

**Tag every product finding.** The parity trap is a documented failure mode:
teams chase feature parity and arrive at a product with no reason to be chosen.

| Tag | Applies when | Default Act |
|-----|--------------|-------------|
| parity-noise | They shipped something we could also ship, and having it changes nothing about why someone picks us | Do nothing, log it |
| differentiation | It touches the axis we compete on — the job we close better, or the switching cost we lower | Route to `/create-prd` or `/hypothesis new` |

The premortem question that decides the tag: *"assume a year from now we have
reached parity on this — why would anyone choose us then?"* If the answer does
not change, it is parity noise.

## 4. Source playbook and ToS boundaries

Ask of each source not "is there data there" but **"does it move at all, and
does the move mean anything?"** Maximizing source count is exactly backwards:
wider coverage → more noise → the analysis stops being read.

| Source | Axis it serves | Practical note |
|--------|----------------|----------------|
| GitHub Releases `.atom` | Features | Free Atom feed, no auth. Only if they ship OSS or a dev tool |
| Changelog / release notes | Features | Published less often than shipped; feeds go stale. Blind spot where changelog is not a first-class artifact |
| Docs / help center | Scenarios | The richest scenario source. Real change cadence is **unknown** — a documented gap, not a measured rate |
| Customer stories / use-case pages | Scenarios, JTBD | What they *added or removed* matters more than what is there. This is what the vendor believes now, not their feature set |
| Pricing page | Pricing, packaging | Vendor-reported change frequencies are contested — do not assume pricing is usually stable. Short-interval checks catch silent experiments a wider look misses; a test-and-revert inside your window stays invisible either way |
| Meta Ad Library API | Positioning | Free, rate-limited. Creative and run dates only — no spend, impressions or audience |
| Google Ads Transparency Center | Positioning | Search / Display / YouTube. Does not overlap Meta — query separately |
| Job postings | Direction | Reported to lead a public announcement by 6–18 months — an estimate without disclosed methodology, so treat the direction as the signal and the interval as loose. Only a cluster counts; a single posting is backfill noise |
| App Store / Play "What's New" | Features | No official feed; listing scrape is brittle against layout and anti-bot |
| Reddit / HN | Anxiety, Habit | Fast-moving and the only honest source on switching friction. Reddit gates new API tokens on prior approval |
| Wayback CDX | All | Returns a snapshot digest — a cheap "did it change at all" check without polling infrastructure |

**Excluded from automated collection**

- **G2 / Capterra** — their terms prohibit automated collection outright,
  including headless browsers and rate-limit workarounds. An operator reading a
  page by hand is not the same act as an agent collecting it; only the second
  is out of bounds here.
- **Paid data** — panel traffic estimates, funding databases, licensed research.
  Traffic panels are unreliable below meaningful volume; funding is cheaper and
  more accurate via web search.
- **Status pages** — uptime only. Zero signal on scenarios, positioning or
  pricing.

**Legal contour**: scraping public pages without a login has been held not to
be a criminal computer-fraud violation in itself, but the leading case ended in
a settlement with a permanent injunction and a six-figure payment. "It is
public data" is therefore **not full cover** — a civil claim for terms
violation remains a separate risk. Design consequence: prefer official feeds
and APIs, and do not automate collection where the terms prohibit it directly.
This is not legal advice.

## 5. Anti-bias floor (non-negotiable per run)

Competitive analysis sits in the documented danger zone for confirmation bias
and halo effect. These four are the floor, not a checklist to consider:

| Bias | How it shows up here | The floor |
|------|----------------------|-----------|
| Confirmation | The analysis quietly justifies the course already chosen | A mandatory, non-empty "why we might be wrong" section, plus a fresh-context evaluator on every run |
| Halo | A polished competitor looks right about everything and gets copied wholesale | At least three weaknesses per competitor, every run, including the ones that impress |
| Survivorship | Only live, visible competitors get analyzed; the dead ones cannot tell us which scenarios never monetized | Dead and pivoted competitors get the **same full analysis** as active ones, never a status-only stub |
| Narrative | Two or three observations become "a trend" | Every finding carries its source. The word "trend" is admissible only across three or more runs |

## 6. Cross-run delta — two independent filter layers

Once state persists between runs, "what changed since last time" becomes
computable — and that is where a monitoring tool most reliably starts lying to
itself. A comparison that reports everything buries the one move that mattered;
a comparison tuned to stay quiet reports nothing, and a competitor who did
nothing looks exactly like a competitor we failed to observe.

Two layers, not one filter with two moods. **Layer 1** asks *is this a change at
all*. **Layer 2** asks *is the change material* — and Layer 2 is the materiality
test in §3 above, reused unchanged, not a second standard.

### Layer 1 — normalization

Compare the two most recent `competitor-watcher` payloads for that competitor,
field by field. The payload is already structured, so this is a field
comparison, not a page diff: no hashing, no CSS-selector normalization, no
scraped-HTML layer. Those exist to survive polling volumes this design never
reaches, and skipping them is the point.

#### Before comparing anything: pick the baseline, then load all of it

Three mechanical steps, in this order. Each one yields a wrong delta when skipped, and all three fail the same way — the comparison reports a fact as new
when it was already on disk, which is indistinguishable from a genuine finding
by the time it reaches the run-file.

1. **Pick the baseline by sorting filenames, not by matching a date.** A
   competitor can hold several snapshots for one date: partial runs write
   `YYYY-MM-DD_2.json`, `_3`, and so on. The baseline is the last entry of the
   sorted list, which is the suffixed file, not the bare-date one. Matching on
   the date string alone silently selects the **older** of two same-day payloads.
2. **Load the whole payload.** Never compare against an excerpt, a summary, or a
   truncated field. Text fields in these payloads routinely run past a thousand
   characters, and anything cut off reads as absent — so a detail that was
   recorded a week ago comes back as this run's discovery.
3. **Match exactly, not by substring.** Checking whether a value already appeared
   needs anchored comparison. `4.99` is a substring of `$34.99`, so a substring
   test answers "already known" for a price that had never been seen — which
   suppresses a real finding rather than inventing a false one. Both directions
   of this error are silent.

None of the three is visible in any count, and all three survive a green
mechanical check. The only defence is doing them in this order before the field
table below is applied.

| Field | Class | Comparison rule |
|-------|-------|-----------------|
| `status` | stable | Literal comparison of the four literals. A change carries its `status_evidence` into the delta row |
| `pricing_packaging` | stable | Structural: tiers, limits, what is gated, what is free |
| `positioning_messaging` | stable | Structural: the claim, who it is for, the words they own |
| `flow` | stable | Ordered-step: steps added, removed or reordered |
| `sources` | noisy | Set comparison. Only an addition carrying a **new claim** surfaces; URL churn between search results does not |
| `third_party_signals` | noisy | A different review of the same thing is not a change. A new force, or a new switching blocker, is |
| `scenarios` | noisy at wording | Rephrasing of the same job is not a change; a job appearing or disappearing is |
| `weaknesses` | needs judgment | Compared **by meaning, not by string** — a rephrasing is not a change |
| `competitor`, `status_evidence` | not diffed | Identity; evidence travels with a `status` change |

A rephrased weakness is the commonest false positive in this table: the watcher
writes prose, and prose varies run to run even when nothing about the competitor
moved. Judging those by meaning is the orchestrator's call at synthesis time,
not a mechanical rule.

A `status` change is never filtered out at Layer 2. A competitor going dead or
pivoting is material by definition — it is the survivorship evidence the whole
run exists to collect.

### Discard logs — what each layer threw away

**Both discard counts are written every run, per layer, including when the count
is zero.** Without them, "we saw no changes" and "we filtered them out" render
identically: the first is a fact about the competitor, the second a fact about
our own filter, and only one of them should ever change a decision.

A field wrongly classed as noisy produces **silent misses** — the failure mode
of any filter that answers to nobody. The discard log is the mitigation, not the
cure: each entry names its competitor and its field, so a field that suppresses
something on every single run becomes visible on the next run instead of never.
The classification above was derived from one run; treat it as a starting point
the discard logs are meant to correct, not as settled.

**The two counts and the delta table must reconcile, and the arithmetic must be
forced rather than asserted.** Fix a denominator — fields compared × competitors
re-shot — and make every comparison land in exactly one of three buckets: logged
in the delta table, discarded at Layer 2, or unchanged. The three must sum to the
denominator. Stating per-field percentages instead invites a count that disagrees
with the table it summarizes.

Name the Layer 2 discards individually rather than only counting them. A bare
number cannot be checked against anything; a list can, and it is the same list the
next run needs in order to notice a field that discards something every time.

## Reference

`references/segment-patch.md` — procedure for `/watch` Step 9.5; read only when
that step's trigger fires.

## When NOT to use this

- Sales enablement artifacts — battlecards live on a real sales team's win/loss
  data, which is a different input than public research.
- Assigning our own AJTBD priority numbers to competitor jobs — see §1.
- Deciding a roadmap directly. Public artifacts are a weak evidence layer: the
  output belongs in `/hypothesis new` or `/create-prd`, not straight into a
  commitment.
