#!/usr/bin/env python3
"""
Dependency Validator for PowerAgents

Extracts and validates dependency references across all artifacts:
- Commands (.claude/commands/*.md)
- Skills (.claude/skills/*/SKILL.md)
- Agents (.claude/agents/*/*.md)

Usage:
    python validate_dependencies.py [scope] [--json] [--errors-only]

Scopes:
    all (default) - Validate all artifacts
    commands      - Validate only commands
    skills        - Validate only skills
    agents        - Validate only agents
    <name>        - Validate specific artifact by name
"""

import os
import re
import sys
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional, Tuple
from collections import defaultdict
from datetime import datetime

# Try to import yaml, fall back to simple parsing
try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

# Where a model is chosen, besides agents and commands
AGENT_EFFORTS = ("low", "medium", "high", "xhigh", "max")
MODEL_SELECTION_FILES = (".poweragents/config.json", "tools/pa/config.example.json",
                         "tools/pa/routing.json")
VERSIONED_MODEL = re.compile(r"claude-(?:[a-z]+-)?\d[\w.-]*")


@dataclass
class Reference:
    """A reference from one artifact to another."""
    source: str          # e.g., "commands/doit"
    target: str          # e.g., "skills/intent-confirmation"
    ref_type: str        # e.g., "skill", "agent", "command"
    pattern: str         # The pattern that matched
    line_num: int = 0    # Line number where found
    is_documentation: bool = False  # Mentions the target, does not depend on it


@dataclass
class Artifact:
    """Represents a PowerAgents artifact."""
    id: str              # e.g., "commands/doit"
    type: str            # "command", "skill", "agent"
    path: Path           # Filesystem path
    name: str            # Just the name part
    frontmatter: Dict = field(default_factory=dict)
    frontmatter_error: Optional[str] = None  # Set when frontmatter failed to parse cleanly
    depends_on: List[str] = field(default_factory=list)
    depended_by: List[str] = field(default_factory=list)
    documents: List[str] = field(default_factory=list)  # Mentioned, not depended on


@dataclass
class ValidationError:
    """A validation error or warning."""
    severity: str        # "error", "warning", "info"
    artifact: str        # Source artifact
    issue: str           # Description
    target: Optional[str] = None  # Target artifact (if reference issue)
    line_num: int = 0


class DependencyValidator:
    """Main validator class."""

    # Regex patterns for extracting references
    # These are intentionally strict to avoid false positives
    SKILL_PATTERNS = [
        # Direct skill loading commands (most reliable)
        (r'Load (?:the )?\`([a-z][a-z0-9-]+)\` skill', 'Load `X` skill'),
        (r'Use (?:the )?\`([a-z][a-z0-9-]+)\` skill', 'Use `X` skill'),
        (r'Apply \`([a-z][a-z0-9-]+)\` skill', 'Apply `X` skill'),
        (r'> Load \`([a-z][a-z0-9-]+)\` skill', '> Load `X` skill'),
        # Alternative formats
        (r'\*\*Load skill\*\*:\s*\`([a-z][a-z0-9-]+)\`', '**Load skill**: `X`'),
        (r'Load skill:\s*\`([a-z][a-z0-9-]+)\`', 'Load skill: `X`'),
        (r'^Skill:\s*([a-z][a-z0-9-]+)\s*$', 'Skill: X'),
        # References in documentation
        (r'See \`([a-z][a-z0-9-]+)\` skill', 'See `X` skill'),
        (r'from \`([a-z][a-z0-9-]+)\` skill', 'from `X` skill'),
        (r'\`([a-z][a-z0-9-]+)\` skill for', '`X` skill for'),
        # List items with skill references (e.g., "- `skill-name` — description")
        (r'^-\s+\`([a-z][a-z0-9-]+)\`\s+[—–-]', 'List: `X` — desc'),
        # Table pattern - only when skill column is labeled
        (r'\| `([a-z][a-z0-9-]+)` \| .*(?:skill|why|reason)', 'Skill table entry'),
    ]

    AGENT_PATTERNS = [
        (r'Use the \`([a-z][a-z0-9-]+)\` agent', 'Use the `X` agent'),
        (r'subagent_type:\s*["\']?([A-Za-z][A-Za-z0-9-]+)["\']?', 'subagent_type: X'),
        (r'subagent_type=["\']?([A-Za-z][A-Za-z0-9-]+)["\']?', 'subagent_type=X'),
        (r'\`([a-z][a-z0-9-]+)\` agent', '`X` agent'),
    ]

    COMMAND_PATTERNS = [
        # Only match /command at word boundary, not in paths
        (r'(?:^|[\s(])/([a-z][a-z0-9-]+)(?=[\s),.]|$)', '/command-name'),
    ]

    # Patterns that should NOT be treated as references
    IGNORE_PATTERNS = [
        r'/dev/',       # filesystem paths
        r'/etc/',
        r'/var/',
        r'/tmp/',
        r'/Users/',
        r'\./',         # relative paths
        r'https?://',   # URLs
        r'```',         # code blocks - skip these lines
        r'^\s*#',       # Comments
    ]

    # Known non-skill names to ignore (documentation artifacts, examples, etc.)
    IGNORE_SKILL_NAMES = {
        # Generic placeholders
        'skill-name', 'skill-name-1', 'skill-name-2', 'my-skill',
        'name', 'description', 'example', 'placeholder',
        # Frontmatter field names
        'user-invocable', 'disable-model-invocation', 'allowed-tools',
        'context', 'agent', 'fork',
        # Common words that might match patterns
        'all', 'commands', 'skills', 'agents', 'none', 'true', 'false',
        'this', 'that', 'success', 'failure', 'error', 'warning',
        # Action verbs
        'create', 'update', 'delete', 'read', 'write', 'fetch',
        # Documentation examples
        'non-existent-skill', 'non-existent', 'missing', 'broken',
        # Category names often used in tables
        'fintech', 'wellness', 'devtools', 'consumer', 'b2b-saas',
        'edtech', 'creative', 'ecommerce', 'material', 'shadcn', 'apple',
        # UI component names (not skills)
        'HeroSection', 'ProcessSteps', 'InteractiveDemo', 'FeaturesGrid',
        'SocialProof', 'DetailedProcess', 'OutcomeSection', 'FAQSection',
        'ComparisonSection', 'CTASection',
        # Misc
        'currency', 'medium', 'nuxt', 'overwhelmed', 'analytical',
        'enthusiastic', 'skeptical',
        # Option keys and tool names (not skills)
        'enter', 'quick', 'full', 'blocker', 'pandoc', 'basictex',
        'segment', 'archetype', 'mode', 'format', 'real', 'practice',
        'path', 'props', 'usage', 'scope', 'domain', 'location', 'naming',
        'brainstorming', 'scoping',
    }

    # Known agent names (to distinguish from skills)
    KNOWN_AGENT_NAMES = {
        'researcher',
        'product-manager', 'tech-researcher', 'market-analyst',
        'product-researcher', 'fullstack-developer', 'code-reviewer',
        'spec-reviewer', 'bug-fixer', 'tester', 'refactor-specialist',
        'frontend-designer', 'design-guide-analyzer', 'technical-writer',
        'content-strategist', 'devils-advocate', 'verification-agent',
        'skill-validator', 'dependency-validator',
        'ajtbd-interviewer', 'persona-simulator', 'job-graph-analyst',
        'hypothesis-generator', 'segment-strategist',
        # Task tool agent types (PascalCase)
        'Explore', 'Plan', 'Bash',
    }

    def __init__(self, base_path: Path):
        self.base_path = base_path
        self.artifacts: Dict[str, Artifact] = {}
        self.references: List[Reference] = []
        self.errors: List[ValidationError] = []

    def discover_artifacts(self, scope: str = "all") -> None:
        """Discover all artifacts in the repository."""

        if scope in ("all", "commands"):
            self._discover_commands()
        if scope in ("all", "skills"):
            self._discover_skills()
        if scope in ("all", "agents"):
            self._discover_agents()

        # If scope is a specific name, filter
        if scope not in ("all", "commands", "skills", "agents"):
            self.artifacts = {
                k: v for k, v in self.artifacts.items()
                if v.name == scope or v.id == scope
            }

    def _discover_commands(self) -> None:
        """Discover all commands."""
        commands_dir = self.base_path / ".claude" / "commands"
        if not commands_dir.exists():
            return

        for cmd_file in commands_dir.glob("*.md"):
            name = cmd_file.stem
            artifact_id = f"commands/{name}"
            self.artifacts[artifact_id] = Artifact(
                id=artifact_id,
                type="command",
                path=cmd_file,
                name=name
            )

    def _discover_skills(self) -> None:
        """Discover all skills."""
        skills_dir = self.base_path / ".claude" / "skills"
        if not skills_dir.exists():
            return

        for skill_dir in skills_dir.iterdir():
            if skill_dir.is_dir():
                skill_file = skill_dir / "SKILL.md"
                if skill_file.exists():
                    name = skill_dir.name
                    artifact_id = f"skills/{name}"
                    self.artifacts[artifact_id] = Artifact(
                        id=artifact_id,
                        type="skill",
                        path=skill_file,
                        name=name
                    )

    def _discover_agents(self) -> None:
        """Discover all agents."""
        agents_dir = self.base_path / ".claude" / "agents"
        if not agents_dir.exists():
            return

        for category_dir in agents_dir.iterdir():
            if category_dir.is_dir():
                for agent_file in category_dir.glob("*.md"):
                    name = agent_file.stem
                    artifact_id = f"agents/{category_dir.name}/{name}"
                    self.artifacts[artifact_id] = Artifact(
                        id=artifact_id,
                        type="agent",
                        path=agent_file,
                        name=name
                    )

    def extract_references(self) -> None:
        """Extract all references from discovered artifacts."""
        for artifact_id, artifact in self.artifacts.items():
            content = artifact.path.read_text(encoding='utf-8')

            # Parse frontmatter
            artifact.frontmatter, artifact.frontmatter_error = self._parse_frontmatter(content)

            # Extract structured references (YAML skills array in agents)
            if artifact.type == "agent" and "skills" in artifact.frontmatter:
                for skill_name in artifact.frontmatter.get("skills", []):
                    target_id = f"skills/{skill_name}"
                    artifact.depends_on.append(target_id)
                    self.references.append(Reference(
                        source=artifact_id,
                        target=target_id,
                        ref_type="skill",
                        pattern="YAML skills: array"
                    ))

            # Extract text-based references
            lines = content.split('\n')
            for line_num, line in enumerate(lines, 1):
                # Skip if line matches ignore patterns
                if any(re.search(p, line) for p in self.IGNORE_PATTERNS):
                    continue

                # Extract skill references
                for pattern, pattern_name in self.SKILL_PATTERNS:
                    for match in re.finditer(pattern, line, re.IGNORECASE):
                        skill_name = match.group(1).lower()
                        # Skip if it's in ignore list or is a known agent name
                        if skill_name in self.IGNORE_SKILL_NAMES:
                            continue
                        if skill_name in self.KNOWN_AGENT_NAMES:
                            continue
                        target_id = f"skills/{skill_name}"
                        if target_id not in artifact.depends_on:
                            artifact.depends_on.append(target_id)
                            self.references.append(Reference(
                                source=artifact_id,
                                target=target_id,
                                ref_type="skill",
                                pattern=pattern_name,
                                line_num=line_num
                            ))

                # Extract agent references (only from commands/skills)
                if artifact.type in ("command", "skill"):
                    for pattern, pattern_name in self.AGENT_PATTERNS:
                        for match in re.finditer(pattern, line, re.IGNORECASE):
                            agent_name = match.group(1).lower()
                            # Find matching agent (may be in any category)
                            target_id = self._find_agent_by_name(agent_name)
                            if target_id and target_id not in artifact.depends_on:
                                artifact.depends_on.append(target_id)
                                self.references.append(Reference(
                                    source=artifact_id,
                                    target=target_id,
                                    ref_type="agent",
                                    pattern=pattern_name,
                                    line_num=line_num
                                ))

                # Extract command references (only meaningful in commands/skills).
                #
                # These are DOCUMENTATION edges, not dependencies. A `/command`
                # mention is a handoff pointer ("run this next") or a routing
                # note — commands are user entry points, nothing loads them at
                # runtime. Counting them as dependencies made every prose
                # mention weigh the same as a real coupling, which inflated
                # blast radius (unrelated artifacts converging on one impact
                # number) and manufactured circular-dependency warnings out of
                # command-to-command handoff chains.
                #
                # They stay in self.references (so the reference matrix and the
                # documentation-only count still see them) but are kept out of
                # depends_on, so cycle detection and blast radius see only real
                # coupling.
                #
                # NOTE (pre-existing, unchanged here): a reference to a command
                # that does NOT exist is silently dropped rather than reported
                # broken — the existence check below gates ref creation itself.
                # Tightening that needs care: the `/name` pattern also fires on
                # ordinary prose, which is presumably why it was gated this way.
                if artifact.type in ("command", "skill"):
                    for pattern, pattern_name in self.COMMAND_PATTERNS:
                        for match in re.finditer(pattern, line):
                            cmd_name = match.group(1)
                            target_id = f"commands/{cmd_name}"
                            # Skip self-references (documentation examples)
                            if target_id == artifact_id:
                                continue
                            # Only add if it's a real command (exists)
                            if target_id in self.artifacts and target_id not in artifact.documents:
                                artifact.documents.append(target_id)
                                self.references.append(Reference(
                                    source=artifact_id,
                                    target=target_id,
                                    ref_type="command",
                                    pattern=pattern_name,
                                    line_num=line_num,
                                    is_documentation=True
                                ))

    def _find_agent_by_name(self, name: str) -> Optional[str]:
        """Find an agent by name (without category)."""
        name_lower = name.lower().replace('-', '')
        for artifact_id, artifact in self.artifacts.items():
            if artifact.type == "agent":
                artifact_name = artifact.name.lower().replace('-', '')
                if artifact_name == name_lower:
                    return artifact_id
        return None

    def _parse_frontmatter(self, content: str) -> Tuple[Dict, Optional[str]]:
        """Parse YAML frontmatter from markdown content.

        Returns (parsed, error). `error` is None when the frontmatter parsed
        cleanly; otherwise a human-readable reason (missing block, missing
        closing delimiter, YAML error, or lines that matched no known syntax).

        The line-shape heuristic in `_simple_yaml_parse` runs unconditionally —
        even when PyYAML is available — so the pass/fail signal is the same on
        every machine regardless of whether PyYAML happens to be installed.
        """
        if not content.startswith('---'):
            return {}, "No frontmatter block found"

        # Find end of frontmatter
        end_match = re.search(r'\n---\n', content[3:])
        if not end_match:
            return {}, "Frontmatter opened with '---' but no closing '---' found"

        yaml_content = content[3:end_match.start() + 3]

        # Machine-independent pass: line-shape heuristic + unrecognized tracking
        fallback_parsed, unrecognized = self._simple_yaml_parse(yaml_content)
        parsed: Dict = fallback_parsed

        if HAS_YAML:
            # More accurate field values when PyYAML is present
            try:
                loaded = yaml.safe_load(yaml_content) or {}
            except yaml.YAMLError as e:
                return {}, f"YAML parse error: {e}"
            if not isinstance(loaded, dict):
                return {}, "YAML parse error: frontmatter is not a mapping"
            parsed = loaded

        if unrecognized:
            preview = unrecognized[0]
            return parsed, (
                f"{len(unrecognized)} line(s) in frontmatter matched neither "
                f"key:value nor list-item syntax — first: {preview!r}"
            )
        return parsed, None

    # Recognizer patterns for the fallback frontmatter parser
    _LIST_ITEM_RE = re.compile(r'^\s*-(?:\s+(.*))?$')
    _KEY_VALUE_RE = re.compile(r'^(\s*)([^\s:#-][^:]*):(?:\s+(.*))?$')
    _BLOCK_SCALAR_RE = re.compile(r'^[|>][-+]?$')

    def _simple_yaml_parse(self, content: str) -> Tuple[Dict, List[str]]:
        """Simple YAML parser for basic frontmatter (fallback when PyYAML not available).

        Returns (parsed, unrecognized). `unrecognized` collects every non-blank,
        non-comment line that matched neither a list item (`- x`, any indent),
        a `key:` / `key: value` line, nor a block-scalar continuation — i.e. the
        lines a permissive parser used to drop silently.
        """
        result: Dict = {}
        unrecognized: List[str] = []
        current_list: Optional[List[str]] = None
        block_key: Optional[str] = None      # key currently accumulating a block scalar
        block_lines: List[str] = []

        for line in content.split('\n'):
            line = line.rstrip()

            # Block scalar continuation: blank or indented lines belong to the block
            if block_key is not None:
                if not line or line[0] in ' \t':
                    block_lines.append(line.strip())
                    continue
                # A non-indented line ends the block
                result[block_key] = '\n'.join(block_lines).strip()
                block_key = None
                block_lines = []

            if not line or line.lstrip().startswith('#'):
                continue

            # List item: any leading whitespace before "- "
            list_match = self._LIST_ITEM_RE.match(line)
            if list_match:
                if current_list is not None:
                    value = (list_match.group(1) or '').strip()
                    if (value.startswith('"') and value.endswith('"')) or \
                       (value.startswith("'") and value.endswith("'")):
                        value = value[1:-1]
                    current_list.append(value)
                else:
                    unrecognized.append(line)
                continue

            # key: value / key: (top-level or nested)
            kv_match = self._KEY_VALUE_RE.match(line)
            if kv_match:
                indent, key, value = kv_match.groups()
                key = key.strip()
                value = (value or '').strip()

                if indent:
                    # Nested mapping line: recognized, but not stored (values unused)
                    continue

                if self._BLOCK_SCALAR_RE.match(value):
                    # Block scalar (|, |-, |+, >, >-, >+): accumulate following lines
                    result[key] = ''
                    block_key = key
                    block_lines = []
                    current_list = None
                elif value == '':
                    # This might be a list or nested structure
                    result[key] = []
                    current_list = result[key]
                else:
                    # Remove quotes if present
                    if (value.startswith('"') and value.endswith('"')) or \
                       (value.startswith("'") and value.endswith("'")):
                        value = value[1:-1]
                    result[key] = value
                    current_list = None
                continue

            unrecognized.append(line)

        # Flush a block scalar that ran to the end of the frontmatter
        if block_key is not None:
            result[block_key] = '\n'.join(block_lines).strip()

        return result, unrecognized

    def compute_reverse_dependencies(self) -> None:
        """Compute depended_by for each artifact."""
        for artifact_id, artifact in self.artifacts.items():
            for dep_id in artifact.depends_on:
                if dep_id in self.artifacts:
                    self.artifacts[dep_id].depended_by.append(artifact_id)

    def validate(self) -> None:
        """Run all validation checks."""
        self._check_broken_references()
        self._check_circular_dependencies()
        self._check_orphans()
        self._check_self_containment()
        self._check_duplicate_agent_skills()
        self._check_frontmatter_parseable()
        self._check_model_pins()
        self._check_agent_effort()

    def _check_broken_references(self) -> None:
        """Check for references to non-existent artifacts."""
        all_artifact_ids = set(self.artifacts.keys())
        all_skill_names = {a.name for a in self.artifacts.values() if a.type == "skill"}
        all_agent_names = {a.name for a in self.artifacts.values() if a.type == "agent"}

        for ref in self.references:
            # Check if target exists
            if ref.target not in all_artifact_ids:
                # For skills, check if just the name exists
                target_name = ref.target.split('/')[-1]
                if ref.ref_type == "skill" and target_name not in all_skill_names:
                    self.errors.append(ValidationError(
                        severity="error",
                        artifact=ref.source,
                        issue=f"Broken reference: {ref.ref_type} '{target_name}' not found",
                        target=ref.target,
                        line_num=ref.line_num
                    ))
                elif ref.ref_type == "agent" and target_name not in all_agent_names:
                    self.errors.append(ValidationError(
                        severity="error",
                        artifact=ref.source,
                        issue=f"Broken reference: {ref.ref_type} '{target_name}' not found",
                        target=ref.target,
                        line_num=ref.line_num
                    ))

    def _check_circular_dependencies(self) -> None:
        """Detect circular dependencies using DFS.

        Note: Self-references (A → A) are ignored as they're typically
        documentation examples, not real dependencies.
        """
        visited = set()
        rec_stack = set()
        cycles = []
        seen_cycles = set()  # Track unique cycles to avoid duplicates

        def dfs(node: str, path: List[str]) -> None:
            visited.add(node)
            rec_stack.add(node)
            path.append(node)

            if node in self.artifacts:
                for neighbor in self.artifacts[node].depends_on:
                    # Skip self-references (documentation examples)
                    if neighbor == node:
                        continue

                    if neighbor in self.artifacts:
                        if neighbor not in visited:
                            dfs(neighbor, path)
                        elif neighbor in rec_stack:
                            # Found cycle
                            cycle_start = path.index(neighbor)
                            cycle = path[cycle_start:] + [neighbor]
                            # Normalize cycle to avoid duplicates (start from smallest)
                            cycle_key = tuple(sorted(cycle[:-1]))
                            if cycle_key not in seen_cycles and len(cycle) > 2:
                                seen_cycles.add(cycle_key)
                                cycles.append(cycle)

            path.pop()
            rec_stack.remove(node)

        for artifact_id in self.artifacts:
            if artifact_id not in visited:
                dfs(artifact_id, [])

        for cycle in cycles:
            self.errors.append(ValidationError(
                severity="warning",  # Changed to warning - cycles may be intentional
                artifact=cycle[0],
                issue=f"Circular dependency: {' → '.join(cycle)}"
            ))

    def _check_orphans(self) -> None:
        """Find artifacts with no incoming references (orphans)."""
        # Entry points that are OK to have no references
        entry_types = {"command", "agent"}  # Commands and agents are invoked directly

        for artifact_id, artifact in self.artifacts.items():
            if artifact.type not in entry_types and not artifact.depended_by:
                self.errors.append(ValidationError(
                    severity="warning",
                    artifact=artifact_id,
                    issue="Orphan: No references to this artifact found"
                ))

    def _check_self_containment(self) -> None:
        """Check that skills don't reference product/lessons/.

        Exception: Template skills that document WHERE to write lessons
        (but don't READ from them) are allowed to mention the path.
        """
        # Skills that document lesson write locations (not reading)
        TEMPLATE_SKILLS = {
            'campaign-results-template',  # Documents where to save campaign results
            'lessons-learned',            # Documents lesson artifact locations
            'lessons-templates',          # Contains templates for lesson files
        }

        for artifact_id, artifact in self.artifacts.items():
            if artifact.type == "skill":
                # Skip template skills that document write locations
                if artifact.name in TEMPLATE_SKILLS:
                    continue

                content = artifact.path.read_text(encoding='utf-8')
                if 'product/lessons/' in content or 'data/lessons/' in content:
                    self.errors.append(ValidationError(
                        severity="error",
                        artifact=artifact_id,
                        issue="Self-containment violation: References product/lessons/"
                    ))

    def _check_duplicate_agent_skills(self) -> None:
        """Check that no agent lists the same skill twice in its `skills:` frontmatter.

        The structured extraction in `extract_references` appends every occurrence
        (no dedup), so duplicates are read straight from the raw frontmatter list.
        """
        for artifact_id, artifact in self.artifacts.items():
            if artifact.type != "agent":
                continue

            skills = artifact.frontmatter.get("skills", [])
            if not isinstance(skills, list):
                continue

            seen: Set[str] = set()
            reported: Set[str] = set()
            for name in skills:
                if name in seen and name not in reported:
                    reported.add(name)
                    self.errors.append(ValidationError(
                        severity="error",
                        artifact=artifact_id,
                        issue=f"Duplicate skill entry in frontmatter: '{name}'"
                    ))
                seen.add(name)

    def _check_model_pins(self) -> None:
        """Check that model selection names families (opus), never versions (claude-opus-5-6).

        A versioned id keeps running the old model after a release. Prices
        (tools/pa/prices.json) and test fixtures need exact ids and are not scanned.
        """
        files = [self.base_path / rel for rel in MODEL_SELECTION_FILES]
        for folder in ("agents", "commands"):
            files += sorted((self.base_path / ".claude" / folder).rglob("*.md"))
        for path in files:
            if not path.is_file():
                continue
            for num, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for pin in VERSIONED_MODEL.findall(line):
                    self.errors.append(ValidationError(
                        severity="error",
                        artifact=str(path.relative_to(self.base_path)),
                        issue=f"Model pinned to a version: '{pin}' - use the family name",
                        line_num=num
                    ))

    def _check_agent_effort(self) -> None:
        """Check that every agent declares an explicit effort.

        Effort is always chosen for the task, never left to a model or account
        default. Exact lower-case levels only.
        """
        for artifact_id, artifact in self.artifacts.items():
            if artifact.type != "agent":
                continue
            effort = artifact.frontmatter.get("effort")
            if effort is None:
                issue = "Agent has no effort: - declare one of " + "|".join(AGENT_EFFORTS)
            elif str(effort) not in AGENT_EFFORTS:
                issue = f"Agent effort '{effort}' is not one of " + "|".join(AGENT_EFFORTS)
            else:
                continue
            self.errors.append(ValidationError(
                severity="error",
                artifact=artifact_id,
                issue=issue
            ))

    def _check_frontmatter_parseable(self) -> None:
        """Check that every agent's frontmatter parsed cleanly.

        Unparseable agent frontmatter makes Claude Code silently drop the agent
        (real incident 2026-07-20), so any recorded parse problem is an error.
        """
        for artifact_id, artifact in self.artifacts.items():
            if artifact.type != "agent":
                continue

            if artifact.frontmatter_error:
                self.errors.append(ValidationError(
                    severity="error",
                    artifact=artifact_id,
                    issue=f"Frontmatter failed to parse: {artifact.frontmatter_error}"
                ))

    def get_hub_analysis(self, top_n: int = 10) -> List[Tuple[str, int, str]]:
        """Get top N most-depended artifacts (hubs)."""
        hubs = []
        for artifact_id, artifact in self.artifacts.items():
            count = len(artifact.depended_by)
            if count > 0:
                risk = "HIGH" if count > 10 else "MEDIUM" if count > 5 else "LOW"
                hubs.append((artifact_id, count, risk))

        hubs.sort(key=lambda x: x[1], reverse=True)
        return hubs[:top_n]

    def generate_report(self, errors_only: bool = False) -> str:
        """Generate markdown validation report."""
        now = datetime.now().strftime("%Y-%m-%d %H:%M")

        # Count by type
        commands = [a for a in self.artifacts.values() if a.type == "command"]
        skills = [a for a in self.artifacts.values() if a.type == "skill"]
        agents = [a for a in self.artifacts.values() if a.type == "agent"]

        error_count = len([e for e in self.errors if e.severity == "error"])
        warning_count = len([e for e in self.errors if e.severity == "warning"])

        report = f"""## Dependency Validation Report

**Date**: {now}
**Artifacts Scanned**: {len(self.artifacts)}

### Summary

| Metric | Count |
|--------|-------|
| Commands | {len(commands)} |
| Skills | {len(skills)} |
| Agents | {len(agents)} |
| Total References | {len(self.references)} |
| — of which documentation-only | {len([r for r in self.references if r.is_documentation])} |
| **Errors** | {error_count} |
| **Warnings** | {warning_count} |

"""

        # Errors section
        errors = [e for e in self.errors if e.severity == "error"]
        if errors:
            report += "### Errors (Must Fix)\n\n"
            report += "| Source | Issue | Line |\n"
            report += "|--------|-------|------|\n"
            for e in errors:
                line_info = f"L{e.line_num}" if e.line_num else "-"
                report += f"| `{e.artifact}` | {e.issue} | {line_info} |\n"
            report += "\n"
        else:
            report += "### Errors\n\nNo errors found.\n\n"

        if not errors_only:
            # Warnings section
            warnings = [e for e in self.errors if e.severity == "warning"]
            if warnings:
                report += "### Warnings (Should Review)\n\n"
                report += "| Artifact | Issue |\n"
                report += "|----------|-------|\n"
                for e in warnings:
                    report += f"| `{e.artifact}` | {e.issue} |\n"
                report += "\n"

            # Hub analysis
            hubs = self.get_hub_analysis()
            if hubs:
                report += "### Hub Analysis (Top 10 Most-Depended)\n\n"
                report += "| Artifact | Dependents | Risk |\n"
                report += "|----------|------------|------|\n"
                for artifact_id, count, risk in hubs:
                    report += f"| `{artifact_id}` | {count} | {risk} |\n"
                report += "\n"

            # Reference matrices (collapsed)
            report += "### Reference Matrix\n\n"

            # Commands → Skills
            cmd_skills = [(a.id, a.depends_on) for a in self.artifacts.values()
                         if a.type == "command" and any("skills/" in d for d in a.depends_on)]
            if cmd_skills:
                report += "<details>\n<summary>Commands → Skills</summary>\n\n"
                report += "| Command | Skills |\n"
                report += "|---------|--------|\n"
                for cmd_id, deps in sorted(cmd_skills):
                    skills_list = [d.split('/')[-1] for d in deps if "skills/" in d]
                    if skills_list:
                        report += f"| `{cmd_id.split('/')[-1]}` | {', '.join(skills_list[:5])}{'...' if len(skills_list) > 5 else ''} |\n"
                report += "\n</details>\n\n"

            # Agents → Skills
            agent_skills = [(a.id, a.depends_on) for a in self.artifacts.values()
                          if a.type == "agent" and any("skills/" in d for d in a.depends_on)]
            if agent_skills:
                report += "<details>\n<summary>Agents → Skills</summary>\n\n"
                report += "| Agent | Skills |\n"
                report += "|-------|--------|\n"
                for agent_id, deps in sorted(agent_skills):
                    skills_list = [d.split('/')[-1] for d in deps if "skills/" in d]
                    if skills_list:
                        report += f"| `{agent_id.split('/')[-1]}` | {', '.join(skills_list)} |\n"
                report += "\n</details>\n\n"

        # Valid count
        valid_count = len(self.artifacts) - len(set(e.artifact for e in self.errors if e.severity == "error"))
        report += f"### Validation Result\n\n"
        report += f"**{valid_count}/{len(self.artifacts)}** artifacts passed validation.\n"

        return report

    def _rel_path(self, path: Path) -> str:
        """Posix path relative to the repo, so the tracked graph holds no home directory."""
        try:
            return Path(path).relative_to(self.base_path).as_posix()
        except ValueError:
            return Path(path).as_posix()

    def to_json(self) -> Dict:
        """Export validation results as JSON."""
        return {
            "timestamp": datetime.now().isoformat(),
            "artifacts": {
                aid: {
                    "type": a.type,
                    "name": a.name,
                    "path": self._rel_path(a.path),
                    "depends_on": a.depends_on,
                    "depended_by": a.depended_by,
                    "documents": a.documents
                }
                for aid, a in self.artifacts.items()
            },
            "references": [
                {
                    "source": r.source,
                    "target": r.target,
                    "type": r.ref_type,
                    "pattern": r.pattern,
                    "line": r.line_num,
                    "documentation": r.is_documentation
                }
                for r in self.references
            ],
            "errors": [
                {
                    "severity": e.severity,
                    "artifact": e.artifact,
                    "issue": e.issue,
                    "target": e.target,
                    "line": e.line_num
                }
                for e in self.errors
            ],
            "summary": {
                "total_artifacts": len(self.artifacts),
                "total_references": len(self.references),
                "error_count": len([e for e in self.errors if e.severity == "error"]),
                "warning_count": len([e for e in self.errors if e.severity == "warning"])
            }
        }


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Validate PowerAgents dependencies")
    parser.add_argument("scope", nargs="?", default="all",
                       help="Scope: all, commands, skills, agents, or specific name")
    parser.add_argument("--json", action="store_true",
                       help="Output as JSON")
    parser.add_argument("--errors-only", action="store_true",
                       help="Only show errors, not warnings")
    parser.add_argument("--save", action="store_true",
                       help="Save report to product/review/")
    parser.add_argument("--save-graph", action="store_true",
                       help="Save dependency graph to .claude/dependency-graph.json")
    parser.add_argument("--quiet", "-q", action="store_true",
                       help="Suppress output (useful with --save-graph)")

    args = parser.parse_args()

    # Find base path (walk up to find .claude directory)
    base_path = Path.cwd()
    while not (base_path / ".claude").exists() and base_path.parent != base_path:
        base_path = base_path.parent

    if not (base_path / ".claude").exists():
        print("Error: Could not find .claude directory", file=sys.stderr)
        sys.exit(1)

    # Run validation
    validator = DependencyValidator(base_path)
    validator.discover_artifacts(args.scope)
    validator.extract_references()
    validator.compute_reverse_dependencies()
    validator.validate()

    # Save dependency graph if requested
    if args.save_graph:
        graph_path = base_path / ".claude" / "dependency-graph.json"
        graph_data = validator.to_json()
        graph_path.write_text(json.dumps(graph_data, indent=2), encoding='utf-8')
        if not args.quiet:
            print(f"Dependency graph saved to: {graph_path}")

    # Output results
    if not args.quiet:
        if args.json:
            print(json.dumps(validator.to_json(), indent=2))
        else:
            report = validator.generate_report(errors_only=args.errors_only)
            print(report)

            if args.save:
                # Save to product/review/
                date_str = datetime.now().strftime("%Y-%m-%d")
                report_path = base_path / "product" / "review" / f"{date_str}_dependency-validation.md"
                report_path.parent.mkdir(parents=True, exist_ok=True)
                report_path.write_text(report, encoding='utf-8')
                print(f"\nReport saved to: {report_path}")

    # Exit with error code if errors found
    error_count = len([e for e in validator.errors if e.severity == "error"])
    sys.exit(1 if error_count > 0 else 0)


if __name__ == "__main__":
    main()
