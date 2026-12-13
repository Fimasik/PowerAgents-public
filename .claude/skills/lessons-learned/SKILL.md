---
name: lessons-learned
description: Use when extracting lessons from finished work ("что мы из этого вынесли", "запиши урок", "write a post-mortem"). Success patterns, prevention rules, post-mortems and the lessons INDEX.
---

# Lessons Learned Skill

Framework for extracting and preserving knowledge from project experiences. The goal is to turn one-off insights into reusable methodology improvements that prevent repeated mistakes and amplify proven approaches.

## When to Auto-Load

- During `/learn` command execution
- After project retrospectives
- When analyzing repeated issues
- When documenting successful patterns
- After `/pizdej` identifies gaps worth capturing

## Artifact Types

| Type | Use When | Template | Output Location |
|------|----------|----------|-----------------|
| **Success Pattern** | Approach worked well, generalizable | `doc-templates` skill | `product/lessons/patterns/` |
| **Prevention Rule** | Issue occurred, preventable with check | `doc-templates` skill | `product/lessons/rules/` |
| **Post-Mortem** | Significant failure, needs deep analysis | `doc-templates` skill | `product/lessons/post-mortems/` |
| **Five Whys** | Quick root cause analysis | `doc-templates` skill | Inline in Post-Mortem or Rule |

## Artifact Selection Decision Tree

```
Did something happen worth capturing?
├── Was the outcome positive?
│   ├── Is the approach reusable in other contexts? → Success Pattern
│   └── Was it a one-off lucky outcome? → Skip (not generalizable)
├── Was the outcome negative?
│   ├── Could a simple check have prevented it? → Prevention Rule
│   ├── Was it a significant incident with timeline? → Post-Mortem
│   └── Need to find root cause first? → Five Whys → then Rule or Post-Mortem
└── Mixed outcome?
    └── Extract positive aspects as Pattern, negative as Rule
```

---

## Extraction Heuristics

These signals help identify when something is worth capturing as a lesson.

### Strong Signals (almost always extract)

- **Repeated mistake**: Same issue appeared before in a different context
- **Surprised by outcome**: "I didn't expect that" — means a mental model was wrong
- **Time sink**: Spent disproportionate time on something that should have been quick
- **Near miss**: Something almost went wrong but was caught late
- **Breakthrough**: A technique dramatically simplified a complex problem
- **Cross-project applicability**: "This would help in other projects too"

### Weak Signals (extract only if generalizable)

- Edge case specific to one codebase
- Issue caused by external dependency bug (not your process)
- Success that depended on unique circumstances
- Problem already covered by an existing lesson

### Extraction Questions

Ask these to determine if the insight is worth a lesson:

1. **Would this help someone who hasn't seen this before?** If no, it's too context-specific.
2. **Can I state the lesson in one sentence?** If not, the insight might not be clear enough yet.
3. **Does the session already show a lesson on this?** If unsure, say so in the lesson; the owner merges duplicates.
4. **Will this still be relevant in 6 months?** Transient issues (library bugs that get patched) are poor lesson candidates.

---

## Inline Guidance by Lesson Type

### Success Patterns

Success patterns capture approaches that worked well and can be reused. The key differentiator from a "note" is that a pattern explains **why** it works — the mechanism — so others can adapt it to different contexts rather than blindly copying steps.

**What makes a good success pattern:**

- **Specific trigger conditions**: Not "when doing development" but "when fixing a bug where feature X works but feature Y doesn't, and both use the same underlying code"
- **Clear mechanism**: Explains the causal chain — why does this approach produce good results?
- **Contra-indications**: When NOT to apply the pattern (prevents overgeneralization)
- **Evidence from discovery**: The concrete instance where this was observed

**Good example:**
> **Pattern: Self-Contained AI Entities**
> "AI system entities must be self-contained and never read from human documentation storage."
> - Clear trigger: designing skills/agents/commands
> - Mechanism: portability + no hidden coupling + faster loading
> - Contra-indication: N/A for non-AI systems
> - Evidence: `verification` skill broke when `product/lessons/` file was missing

**Bad example:**
> "Good architecture helps."
> - No trigger conditions
> - No mechanism (what makes architecture "good"?)
> - No evidence
> - Not actionable

**Reusability classification:**
- **High**: Applies across projects and task types (e.g., self-contained-ai-entities)
- **Medium**: Applies within a specific domain but across projects (e.g., deferred-operation-context)
- **Context-specific**: Applies only in narrow circumstances (consider whether it's worth capturing)

### Prevention Rules

Prevention rules turn past failures into checkable gates. The defining characteristic of a good rule is that it can be answered **yes or no** — it's a binary check, not a vague admonition.

**What makes a good prevention rule:**

- **Checkable**: Can be verified with a concrete action (grep, test, review)
- **Specific trigger**: Describes exactly when the check should run
- **Failure response**: What to do if the check fails
- **Integration point**: Where in the workflow this check lives (which command, which phase)

**Good example:**
> **Rule: Similar Location Audit**
> "When changing any config file, grep for the same action in all other config locations."
> - Trigger: any change to .yml, Dockerfile, .env, Makefile
> - Check: `grep -rn "action" .github/workflows/ Dockerfile* docker-compose*`
> - Failure response: fix unverified locations before claiming done
> - Integrated into: /ship Phase 2 self-review, /pizdej delivery lens (blast radius)

**Bad example:**
> "Always check everything."
> - Not specific (check what? where?)
> - No trigger condition
> - No failure response
> - Can't be integrated anywhere

**Severity classification:**
- **Critical**: Blocks completion; has prevented or would prevent data loss, deployment failures, or security issues
- **High**: Should always be followed for its applicable task types; failure leads to wasted time or broken functionality
- **Medium**: Good practice; failure leads to suboptimal outcomes but not breakage
- **Low**: Nice to have; marginal improvement

### Post-Mortems

Post-mortems are reserved for significant incidents — situations where something went meaningfully wrong and a simple prevention rule isn't sufficient to capture the full learning. They provide a timeline, root cause analysis, and multiple action items.

**When a post-mortem is warranted (vs just a prevention rule):**

- The incident had a timeline (detection → response → resolution)
- Multiple contributing factors, not just one missed check
- Systemic issues were revealed (not just a single oversight)
- Multiple artifacts need to be created from the same incident

**What makes a good post-mortem:**

- **Blameless**: Focuses on systems and processes, not individual errors. Ask "what allowed this to happen?" not "who caused this?"
- **Complete timeline**: Captures the sequence of events so the failure mode is understood
- **Root cause via 5 Whys**: Doesn't stop at the surface cause — digs until a systemic issue is found
- **Concrete actions**: Every insight maps to a specific action item with a clear owner and status
- **Artifacts spawned**: Lists the prevention rules, skill updates, and quality gate changes that came from this post-mortem

**Good post-mortem structure:**
> Timeline → What happened → 5 Whys → Contributing factors → Actions taken → Prevention measures → Artifacts created

**Bad post-mortem signals:**
> - Stops at "we made a mistake" without asking why the system allowed it
> - No action items, just narrative
> - Actions are vague ("be more careful next time")
> - No artifacts created — the post-mortem exists in isolation

---

## Quality Criteria for Lessons

Every lesson must pass these five criteria. Use this as a final checklist before saving.

### The SAVID Checklist

| Criterion | Question | Failure Mode |
|-----------|----------|--------------|
| **S**pecific | Can someone unfamiliar with the context understand exactly what to do? | "Be careful with configs" — too vague |
| **A**ctionable | Is there a clear, concrete action or check? | "Understand the codebase better" — not actionable |
| **V**erified | Is there evidence from at least one real instance? | Theoretical rules without evidence tend to be wrong |
| **I**ntegrated | Is it connected to at least one skill, agent, command, or checklist? | Isolated lessons get forgotten and never applied |
| **D**iscoverable | Was its INDEX.md entry written, with tags and a category? | Undiscoverable lessons provide zero value |

### Quality Comparison

**Strong lesson:**
```
Name: grep-all-callers
Specific: "Grep ALL function callers before claiming a fix is complete"
Actionable: Run `grep -rn "functionName" src/` and verify each caller
Verified: Wizard data loss incident — fixed function but missed 2 callers
Integrated: Added to /pizdej blast radius check and questions
Discoverable: INDEX tags: verification, blast-radius, bug-fix, data-flow
```

**Weak lesson:**
```
Name: be-thorough
Specific: FAIL "Be thorough when fixing bugs"
Actionable: FAIL No concrete action defined
Verified: FAIL No specific incident cited
Integrated: FAIL Not connected to any workflow
Discoverable: FAIL Not in INDEX, no tags
```

### Common Quality Failures

| Failure | How to Fix |
|---------|------------|
| Lesson is too broad ("always test") | Narrow to specific trigger and check |
| No evidence cited | Add the discovery instance with date and context |
| Lesson duplicates existing one | Update existing lesson instead; add new evidence |
| Not integrated into workflow | Identify at least one command/agent/skill to update |
| Missing from INDEX | Add to Recent Lessons, By Category, Search Tags |

---

## Integration with INDEX.md

INDEX.md is write-only: edit it to register a lesson, never read it to decide anything.

The INDEX file at `product/lessons/INDEX.md` is the central registry for all lessons. A lesson that isn't in INDEX effectively doesn't exist — the owner won't find it.

### INDEX Update Checklist

After creating any lesson artifact, update these INDEX sections:

1. **Quick Stats**: Increment the count for the artifact type
2. **Recent Lessons**: Add entry at the top of the table with date, type, name (linked), context, and impact
3. **By Category**: Add to the appropriate category table (Development, Research, Product, Design) — create new categories if needed
4. **By Severity** (rules only): Add under the correct severity level
5. **Success Patterns** (patterns only): Add under the correct reusability level
6. **Search Tags**: Add the lesson's tags

### Tag Guidelines

- Pick tags from the artifact itself; the owner normalises them
- Each lesson should have 2-5 tags
- Tags should be specific enough to be useful but general enough to group related lessons
- Use kebab-case for multi-word tags

### Filename Conventions

- Use kebab-case: `similar-location-audit.md`, not `SimilarLocationAudit.md`
- Be descriptive but concise: 2-4 words
- Patterns: describe the approach (`structured-task-workflow`, `consolidation-over-proliferation`)
- Rules: describe the check (`grep-all-callers`, `research-before-implement`)
- Post-mortems: describe the incident (`wizard-data-loss`, `ci-pipeline-failure`)

### Cross-Referencing

- Link to related lessons in the "Related" section of each artifact
- If a post-mortem spawns prevention rules, link them bidirectionally
- If a pattern and rule are complementary, reference each other

---

## Post-Creation: Methodology Integration

A lesson's value is proportional to how deeply it's integrated into the working methodology. Creating the artifact is step one; integration is what makes it actually prevent future issues or amplify future successes.

### Integration Decision Table

| Lesson Type | Primary Integration | Secondary Integration |
|-------------|--------------------|-----------------------|
| Prevention Rule | Add check to relevant command (e.g., /pizdej, /ship) | Update related skill with the check |
| Success Pattern | Reference in relevant agent's workflow | Add to skill's best practices |
| Post-Mortem | Create prevention rules from action items | Update quality gates if severity warrants |

### Also Update

- `docs/guidelines-changelog.md` — Log the change with date, description, and trigger
- Related skills — If a lesson changes how a skill should work, render a `## Proposed skill diff` section in the lesson artifact (target file, exact old → new text). Changes to `.claude/` require explicit user approval — propose, never auto-apply
- CLAUDE.md — Only for architectural-level lessons that affect the whole system (same rule: propose, never auto-apply)

---

## Checklists

### Pre-Learning (Before extracting)

- [ ] Clear outcome identified (success or failure)
- [ ] Sufficient context documented (what happened, when, in what project)
- [ ] Not an edge case (generalizable to other situations)
- [ ] Root cause understood (for failures — use 5 Whys if unclear)
- [ ] Pattern recognizable (for successes — can articulate the mechanism)

### Post-Learning (After creating)

- [ ] Artifact created in correct `product/lessons/[type]/` directory
- [ ] `product/lessons/INDEX.md` updated (all 6 sections)
- [ ] `docs/guidelines-changelog.md` updated with change entry
- [ ] Integration points identified and implemented (at least one)
- [ ] Related lessons cross-referenced bidirectionally
- [ ] Lesson passes SAVID checklist

## Anti-Patterns

| Anti-Pattern | Problem | Instead |
|--------------|---------|---------|
| **Vague lessons** | "Be more careful" | Specific trigger + concrete check + failure response |
| **Blame-focused** | "X made a mistake" | System improvement: "What allowed this to happen?" |
| **Isolated lessons** | Not integrated into workflow | Connect to at least one command/agent/skill |
| **One-time lessons** | Created but never referenced | Add to INDEX with tags; integrate into workflow |
| **Untested rules** | No verification data | Track effectiveness in the rule's tracking table |
| **Duplicate lessons** | Same insight captured twice | Update existing lesson; add new evidence |
| **Over-broad lessons** | "Always verify everything" | Narrow scope to specific trigger and context |

## Integration Points

| Skill/Agent | Integration |
|-------------|-------------|
| `verification` | Uses reflection framework — lessons feed reflection criteria |
| `cognitive-bias-detector` | Checks for bias in lessons (confirmation bias, survivorship bias) |
| `evaluator` | Feeds lessons from verifications — primary source of prevention rules |
| `evaluator` | Challenges lesson validity — prevents premature generalization |
| `doc-templates` | Provides full markdown templates for each artifact type |

## Creating Artifacts

Load `doc-templates` skill for full templates before creating artifacts.

**File Locations:**
- Success patterns: `product/lessons/patterns/`
- Prevention rules: `product/lessons/rules/`
- Post-mortems: `product/lessons/post-mortems/`
- Index: `product/lessons/INDEX.md`
- Changelog: `docs/guidelines-changelog.md`
