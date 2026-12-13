---
name: image-analysis
description: Use whenever the user shares a screenshot, mockup, wireframe or annotated image, or is about to ("вот скриншот", "посмотри на макет", "see the red marks"). Enumerate everything visible before interpreting, so no requirement is missed.
---

# Image Analysis Protocol

When a user shares an image, follow this sequence strictly. The goal is to prevent confirmation bias — the tendency to stop looking once you've found "enough" items — and to ensure no requirement is missed regardless of image type.

## Step 0: Classify the image

Before analyzing content, determine what you're looking at. This decides which path to follow.

| Type | Indicators | Path |
|------|-----------|------|
| **Annotated screenshot** | Colored markers, arrows, text overlays, numbered callouts, hand-drawn circles | Full protocol (Steps 1-5) |
| **Clean design spec** | Figma export, polished mockup, no annotations, specific layout/styling | Design extraction path (Step 1d) |
| **Bug report** | Error state visible, broken layout, console overlay, "this is wrong" context | Bug analysis path (Step 1b) |
| **Comparison pair** | Two or more images, "before/after", "current vs. desired", side-by-side | Comparison path (Step 1c) |
| **Wireframe/sketch** | Low-fidelity, hand-drawn or Balsamiq-style, placeholder content | Wireframe path (Step 1d with layout focus) |

**Multi-image detection:** If the user shares multiple images in one message, classify each separately. Process them in order, noting cross-image relationships (e.g., "Image 1 shows mobile, Image 2 shows desktop").

## Step 1: Enumerate everything visual

List ALL visually distinct elements before doing anything else. Look for:
- Text in any language (annotations can mix languages)
- Colored highlights, boxes, arrows, circles
- Underlined or bold text overlaid on the image
- Numbered callout badges (circled numbers, lettered markers) — common in CleanShot, Loom, Jam, Figma comments
- Strike-through text (indicating removal)
- Elements that look like page content but appear in annotation colors
- Emojis used as markers

**Discard tool artifacts:** Cursor/pointer images, recording-tool spotlights, Loom watermarks, screen-capture UI chrome — these are not annotations.

Write a numbered list. For each item, note its **color** — annotations often use color to link a comment to the element it refers to. If the screenshot uses multiple annotation colors, map each color to its corresponding UI element (e.g., a red arrow pointing to a heading + red text with the instruction = they go together).

Do not classify or filter during this step — just count, describe, and note colors.

**If color-pairing is ambiguous** (dark background, multiple similar hues, or annotation tool doesn't use distinct colors): fall back to **spatial proximity** as the primary signal. Note the ambiguity for Step 4.

**Why this matters:** Classifying while enumerating causes premature filtering. Your brain decides "that's not an annotation" before you've even finished looking. Separate observation from interpretation.

### Step 1b: Bug report path

If the image shows an error state or visual bug:
1. Identify the **error state** — what's visually wrong (broken layout, missing element, wrong data, error message)
2. Identify the **expected state** — from user's description or from annotations on the image
3. Note the **viewport/device** — mobile, desktop, specific browser if visible
4. Look for **console errors** or **network errors** visible in the screenshot
5. Proceed to Step 3 (cross-reference with code to find the failure point)

### Step 1c: Comparison path

If the user shares multiple images or a side-by-side comparison:
1. Label each image/frame (e.g., "Current state", "Desired state", "Competitor", "Mobile", "Desktop")
2. For each image, run Step 1 enumeration separately
3. Create a **diff list**: what's different between images? What changed, what was added, what was removed?
4. Note which image represents the **target** — the desired end state
5. Proceed to Step 2 with the diff list as your requirements

### Step 1d: Design spec / wireframe path

If the image is a clean design (no annotations):
1. Extract **layout structure** — component hierarchy, grid/flex patterns, section ordering
2. Extract **design tokens** — colors (note hex values where distinguishable), font sizes (relative scale), spacing patterns, border radii
3. Extract **content** — all text, image placeholders, icon types
4. Note **responsive signals** — if the design shows a specific viewport, note which one
5. Note **interactive states** if visible — hover, active, disabled, loading indicators
6. Proceed to Step 4 (count verification) with extracted requirements

## Step 2: Interpret each annotation from context

Annotations are not always explicit instructions. There are three types:

- **Explicit instructions** — contain a verb: "change X", "add Y", "remove Z". Action is clear.
- **Implicit/contextual annotations** — just text or a phrase without a verb. You must infer the action from spatial position, proximity to existing elements, and what makes sense in the UI.
- **Asset replacement** — annotation points to an image, icon, or media element (not text). The instruction is to swap the visual asset, not modify text.

**How to interpret contextual annotations:**
1. Check color — does the annotation share a color with a highlight/box around a specific element? If so, they're paired
2. Check spatial proximity — what UI element is nearest?
3. Ask: does the annotation text make sense as a replacement for that element's text?
4. If yes — it's a text replacement, not a new element
5. If it points to an image/icon — it's an asset replacement
6. If no nearby element and no color match — it may be a new element to add, but confirm with the user

**Example:** An annotation "Try for free" positioned near a trust indicator "Free" means change "Free" -> "Try for free". Not "add a new Try for free link."

**Default bias depends on context:**
- **Existing app with established components:** Default toward modifying existing elements. Adding new elements is a bigger change — require stronger evidence.
- **Greenfield project or full redesign:** No modification default. Treat each annotation as a new requirement to implement.
- **When unsure:** Ask the user whether this is a modification to existing UI or a new build.

## Step 3: Cross-reference with code (if codebase exists)

**Skip this step if:** no codebase exists yet (pre-code design phase), the image is for research/reference purposes, or you're in a non-implementation context.

For each item, check if it exists in the current codebase:
- **Exists + has annotation** -> modify the existing element
- **Exists + no annotation** -> leave alone
- **Does NOT exist + visible on image** -> likely needs to be added, but verify it's not a text change to a nearby element first

## Step 4: Count verification

Before starting work, state:
> "I see N requirements on this image: [list them numbered]"

Format each item as an actionable requirement:
```
1. [MODIFY] "Free" badge -> "Try for free" (red annotation near pricing card)
2. [ADD] New testimonial section below hero (blue arrow, no existing match)
3. [REPLACE] Hero image -> product screenshot (green circle around current stock photo)
4. [REMOVE] "Beta" tag from nav (strike-through annotation)
```

**Interactive mode:** Wait for user confirmation that N is correct. This one sentence catches most missed items.

**Autonomous mode** (no interactive session, `--auto` pipelines): Proceed with the enumerated list. Flag uncertain items inline as `[NEEDS CONFIRMATION]` rather than blocking. Group uncertain items at the end of the list for easy review.

## Step 5: Work through the list

Address items sequentially, checking off each one. After completing all items, re-read the original list and verify nothing was skipped.

**Ambiguity escalation:** If more than one interpretation is plausible for an annotation AND the change is non-trivial (not a simple text swap), stop and ask the user rather than guessing. For trivial changes, pick the most likely interpretation and note the alternative.
