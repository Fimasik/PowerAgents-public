---
description: Synthesize job graph from AJTBD interview data with prioritization and recommendations
disable-model-invocation: true
allowed-tools: Task, TaskCreate, TaskUpdate, TaskList, TaskGet
argument-hint: [--from-file path] [--visualize] [--priorities] [segment]
---

# Job Graph Command

Synthesize AJTBD interview data into actionable job graphs with prioritization.

## Output Formats

1. **Mermaid diagram** - Visual job hierarchy
2. **Structured text list** - Detailed analysis

## Pipeline

| Phase | Agent | Gate | Output |
|-------|-------|------|--------|
| 0. Confirmation | Orchestrator | Interview files identified | Analysis plan |
| 1. Gather Input | Orchestrator | Files read | Interview data |
| 2. Analysis | job-graph-analyst | Jobs extracted | Consolidated jobs |
| 3. Generate Outputs | job-graph-analyst | Visualizations created | Mermaid + Text |
| 4. Save | Orchestrator | File created | Job graph document |

## Arguments

| Flag | Effect |
|------|--------|
| `--from-file [path]` | Parse specific interview transcript(s) |
| `--visualize` | Generate Mermaid diagram only |
| `--priorities` | Focus on priority matrix |
| `--compare` | Compare multiple segments |

## Intent Confirmation

```markdown
## Job Graph Synthesis: [segment]

**Input**: [source]
**Output**: [Full / Visualization / Priorities]

### Plan
1. Extract jobs from interview data
2. Consolidate similar jobs
3. Map hierarchy (higher → main → lower)
4. Calculate priority scores
5. Four Forces analysis for top jobs
6. Visualizations + recommendations

**Continue?** (Enter / provide files)
```

## Task Creation

```
1. TaskCreate: "Gather Input"
2. TaskCreate: "Analysis" (blockedBy: [1])
3. TaskCreate: "Generate Outputs" (blockedBy: [2])
4. TaskCreate: "Save & Recommendations" (blockedBy: [3])
```

## Gather Input

### IF `--from-file` specified
Read and parse interview files.

### IF no files specified
Search for interviews in `product/research/interviews/`.
Ask user to select: all / specific / by segment.

### IF no interviews found
Prompt for:
1. Run interviews first: `/interview [product] [segment]`
2. Provide data manually
3. Specify file path

## Dispatch to Agent

Send to: `job-graph-analyst`

With context:
- [N] interviews
- Segment name
- Focus: full / priorities / visualization

Agent generates:
- Consolidated jobs across interviews
- Job hierarchy map
- Priority scores (Importance × Frequency × GAP / 5)
- Four Forces analysis for top jobs
- Mermaid diagram + structured text
- Recommendations

## Save Output

```
product/research/job-graphs/YYYY-MM-DD_[segment].md
```

## Next Steps

```
/create-prd [top-job-name]
/pizdej [job-graph-findings]
/interview [product] [segment] (if more interviews needed)
/research --type=product [job-name] (deep dive)
```

## Priority Thresholds

Categories come from the AJTBD Priority thresholds in the `ajtbd-methodology` skill (`SKILL.md` → Prioritization Matrix → Algorithm 1).

## Usage Examples

```bash
# Full job graph from all interviews
/job-graph "gift givers"

# From specific file
/job-graph --from-file product/research/interviews/2024-12-30_parents_001.md

# Visualization only
/job-graph --visualize "young professionals"

# Priority analysis
/job-graph --priorities "budget-conscious users"

# Compare segments
/job-graph --compare "power users" "casual users"
```
