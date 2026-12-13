---
description: Launch AJTBD interview session with real users or practice with simulated personas
disable-model-invocation: true
allowed-tools: Task, TaskCreate, TaskUpdate, TaskList, TaskGet
argument-hint: [product] [segment] [--practice] [--quick]
---

# AJTBD Interview Command

Launch structured AJTBD interview sessions.

## Arguments (Claude Code 2.1.19+)

| Arg | Syntax | Description |
|-----|--------|-------------|
| Product | `$0` | Product name (required) |
| Segment | `$1` | Target segment (required) |
| Flags | remaining | --practice, --quick |

## Pipeline

| Phase | Agent | Duration | Output |
|-------|-------|----------|--------|
| 0. Confirmation | Orchestrator | 1 min | Session plan |
| 1. Discovery | Orchestrator | 2 min | Context gathered |
| 2. Interview | ajtbd-interviewer OR persona-simulator | 20-60 min | Interview transcript |
| 3. Documentation | Agent | 5 min | Structured job card |

## Intent Confirmation

```markdown
## Interview Setup: [product] — [segment]

**Mode**: [Real Interview / Practice]
**Format**: [Full 60-min / Quick 20-min]

### Agent
- Real: `ajtbd-interviewer` (you interview, AI documents)
- Practice: `persona-simulator` (AI plays user, you practice)

**Continue?** (Enter / --practice)
```

## Task Creation

```
1. TaskCreate: "Preparation"
2. TaskCreate: "Interview Execution" (blockedBy: [1])
3. TaskCreate: "Documentation" (blockedBy: [2])
```

## Discovery

Ask user:
1. Job hypothesis (what you think their main job is)
2. Solution hypothesis (if known)
3. Research goal (what decision will this inform)
4. Qualifying criteria (how to verify segment fit)

## Route to Agent

### IF `--practice` flag
Dispatch to: `persona-simulator`
- Simulate realistic user persona
- Full AJTBD interview practice
- Feedback on interview technique

### ELSE (real interview)
Dispatch to: `ajtbd-interviewer`
- Guide through 5 interview phases
- Document responses in real-time
- Generate job card

## Save Output

```
product/research/interviews/YYYY-MM-DD_[segment]_[participant-id].md
```

## Flags

| Flag | Effect |
|------|--------|
| `--practice` | Use persona-simulator instead of real interview |
| `--quick` | 20-minute abbreviated format |
| `--verbose` | Show all methodology notes |

## Next Steps

After interview:
- `/job-graph --from-file [interview-file]` — synthesize
- `/create-prd [job-name]` — create task from insights
