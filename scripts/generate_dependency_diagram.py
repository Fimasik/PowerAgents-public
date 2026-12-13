#!/usr/bin/env python3
"""
Dependency Diagram Generator for PowerAgents

Generates Mermaid diagrams from the dependency graph.

Usage:
    python generate_dependency_diagram.py                  # Full diagram
    python generate_dependency_diagram.py --focus=skill    # Focus on skills
    python generate_dependency_diagram.py --artifact=X     # Focus on one artifact
    python generate_dependency_diagram.py --hubs           # Only show hubs
    python generate_dependency_diagram.py --save           # Save to product/review/

Output:
    Mermaid diagram code that can be:
    - Pasted into GitHub markdown
    - Rendered with mermaid-cli
    - Viewed in VS Code with Mermaid extension
"""

import sys
import json
import argparse
from pathlib import Path
from typing import Dict, List, Set, Optional
from datetime import datetime


class DiagramGenerator:
    """Generate Mermaid diagrams from dependency graph."""

    # Color scheme by artifact type
    COLORS = {
        'command': '#4a90d9',   # Blue
        'skill': '#50c878',     # Green
        'agent': '#f39c12',     # Orange
    }

    STYLES = {
        'command': 'fill:#4a90d9,stroke:#2c5282,color:#fff',
        'skill': 'fill:#50c878,stroke:#2d6a4f,color:#fff',
        'agent': 'fill:#f39c12,stroke:#b87333,color:#fff',
    }

    def __init__(self, graph_path: Path):
        self.graph_path = graph_path
        self.graph_data = self._load_graph()
        self.artifacts = self.graph_data.get('artifacts', {})

    def _load_graph(self) -> Dict:
        """Load dependency graph from JSON."""
        if not self.graph_path.exists():
            raise FileNotFoundError(f"Dependency graph not found: {self.graph_path}")
        return json.loads(self.graph_path.read_text(encoding='utf-8'))

    def _sanitize_id(self, artifact_id: str) -> str:
        """Convert artifact ID to valid Mermaid node ID."""
        return artifact_id.replace('/', '_').replace('-', '_')

    def _get_label(self, artifact_id: str) -> str:
        """Get short label for artifact."""
        parts = artifact_id.split('/')
        return parts[-1]

    def generate_full_diagram(self, max_nodes: int = 100) -> str:
        """Generate full dependency diagram."""
        lines = [
            "```mermaid",
            "flowchart LR",
            "",
            "    %% Styles",
            f"    classDef command {self.STYLES['command']}",
            f"    classDef skill {self.STYLES['skill']}",
            f"    classDef agent {self.STYLES['agent']}",
            "",
            "    %% Subgraphs by type",
        ]

        # Group by type
        commands = []
        skills = []
        agents = []

        for aid, artifact in self.artifacts.items():
            if artifact['type'] == 'command':
                commands.append(aid)
            elif artifact['type'] == 'skill':
                skills.append(aid)
            elif artifact['type'] == 'agent':
                agents.append(aid)

        # Limit nodes if too many
        if len(self.artifacts) > max_nodes:
            # Keep only artifacts with dependencies
            important = set()
            for aid, artifact in self.artifacts.items():
                if artifact.get('depends_on') or artifact.get('depended_by'):
                    important.add(aid)
            commands = [c for c in commands if c in important]
            skills = [s for s in skills if s in important]
            agents = [a for a in agents if a in important]

        # Commands subgraph
        if commands:
            lines.append("    subgraph Commands")
            for cmd in sorted(commands)[:30]:
                node_id = self._sanitize_id(cmd)
                label = self._get_label(cmd)
                lines.append(f"        {node_id}[{label}]:::command")
            lines.append("    end")
            lines.append("")

        # Skills subgraph
        if skills:
            lines.append("    subgraph Skills")
            for skill in sorted(skills)[:40]:
                node_id = self._sanitize_id(skill)
                label = self._get_label(skill)
                lines.append(f"        {node_id}[{label}]:::skill")
            lines.append("    end")
            lines.append("")

        # Agents subgraph
        if agents:
            lines.append("    subgraph Agents")
            for agent in sorted(agents)[:25]:
                node_id = self._sanitize_id(agent)
                label = self._get_label(agent)
                lines.append(f"        {node_id}[{label}]:::agent")
            lines.append("    end")
            lines.append("")

        # Add edges
        lines.append("    %% Dependencies")
        edge_count = 0
        max_edges = 200

        for aid, artifact in self.artifacts.items():
            if edge_count >= max_edges:
                break
            for dep in artifact.get('depends_on', []):
                if dep in self.artifacts and edge_count < max_edges:
                    src = self._sanitize_id(aid)
                    dst = self._sanitize_id(dep)
                    lines.append(f"    {src} --> {dst}")
                    edge_count += 1

        lines.append("```")
        return '\n'.join(lines)

    def generate_focused_diagram(self, artifact_id: str, depth: int = 2) -> str:
        """Generate diagram focused on one artifact and its neighbors."""
        if artifact_id not in self.artifacts:
            # Try to find by name
            for aid in self.artifacts:
                if aid.endswith(f'/{artifact_id}'):
                    artifact_id = aid
                    break
            else:
                raise ValueError(f"Artifact not found: {artifact_id}")

        # BFS to find neighbors
        neighbors = {artifact_id}
        current_layer = {artifact_id}

        for _ in range(depth):
            next_layer = set()
            for node in current_layer:
                if node in self.artifacts:
                    # Add dependencies
                    for dep in self.artifacts[node].get('depends_on', []):
                        if dep in self.artifacts:
                            next_layer.add(dep)
                    # Add dependents
                    for dep in self.artifacts[node].get('depended_by', []):
                        if dep in self.artifacts:
                            next_layer.add(dep)
            neighbors.update(next_layer)
            current_layer = next_layer

        # Generate diagram with only these nodes
        lines = [
            "```mermaid",
            "flowchart TB",
            "",
            "    %% Styles",
            f"    classDef command {self.STYLES['command']}",
            f"    classDef skill {self.STYLES['skill']}",
            f"    classDef agent {self.STYLES['agent']}",
            "    classDef focus fill:#e74c3c,stroke:#c0392b,color:#fff",
            "",
            f"    %% Focus: {artifact_id}",
            "",
        ]

        # Add nodes
        for aid in sorted(neighbors):
            artifact = self.artifacts[aid]
            node_id = self._sanitize_id(aid)
            label = self._get_label(aid)
            node_type = artifact['type']

            if aid == artifact_id:
                lines.append(f"    {node_id}[[\"{label}\"]]:::focus")
            else:
                lines.append(f"    {node_id}[\"{label}\"]:::{node_type}")

        lines.append("")

        # Add edges (only between neighbors)
        lines.append("    %% Dependencies")
        for aid in neighbors:
            for dep in self.artifacts[aid].get('depends_on', []):
                if dep in neighbors:
                    src = self._sanitize_id(aid)
                    dst = self._sanitize_id(dep)
                    lines.append(f"    {src} --> {dst}")

        lines.append("```")
        return '\n'.join(lines)

    def generate_hubs_diagram(self, top_n: int = 15) -> str:
        """Generate diagram showing only hub artifacts."""
        # Find hubs
        hubs = []
        for aid, artifact in self.artifacts.items():
            count = len(artifact.get('depended_by', []))
            if count > 0:
                hubs.append((aid, count))

        hubs.sort(key=lambda x: x[1], reverse=True)
        hubs = hubs[:top_n]

        lines = [
            "```mermaid",
            "flowchart LR",
            "",
            "    %% Hub Analysis - Most Depended Artifacts",
            "",
            "    %% Styles",
            f"    classDef command {self.STYLES['command']}",
            f"    classDef skill {self.STYLES['skill']}",
            f"    classDef agent {self.STYLES['agent']}",
            "    classDef critical fill:#e74c3c,stroke:#c0392b,color:#fff",
            "    classDef high fill:#f39c12,stroke:#d68910,color:#fff",
            "",
        ]

        # Add hub nodes with size indication
        for aid, count in hubs:
            artifact = self.artifacts[aid]
            node_id = self._sanitize_id(aid)
            label = f"{self._get_label(aid)}\\n({count})"

            if count >= 10:
                lines.append(f"    {node_id}[[\"{label}\"]]:::critical")
            elif count >= 5:
                lines.append(f"    {node_id}[[\"{label}\"]]:::high")
            else:
                lines.append(f"    {node_id}[\"{label}\"]:::{artifact['type']}")

        lines.append("")

        # Add edges between hubs only
        hub_ids = {h[0] for h in hubs}
        lines.append("    %% Dependencies between hubs")
        for aid, _ in hubs:
            for dep in self.artifacts[aid].get('depends_on', []):
                if dep in hub_ids:
                    src = self._sanitize_id(aid)
                    dst = self._sanitize_id(dep)
                    lines.append(f"    {src} --> {dst}")

        lines.append("```")
        return '\n'.join(lines)

    def generate_type_diagram(self, artifact_type: str) -> str:
        """Generate diagram for one artifact type."""
        filtered = {
            aid: a for aid, a in self.artifacts.items()
            if a['type'] == artifact_type
        }

        lines = [
            "```mermaid",
            "flowchart TB",
            "",
            f"    %% {artifact_type.title()}s Dependency Graph",
            "",
            f"    classDef {artifact_type} {self.STYLES[artifact_type]}",
            "",
        ]

        # Add nodes
        for aid in sorted(filtered.keys()):
            node_id = self._sanitize_id(aid)
            label = self._get_label(aid)
            lines.append(f"    {node_id}[\"{label}\"]:::{artifact_type}")

        lines.append("")

        # Add edges (only within type)
        lines.append("    %% Internal dependencies")
        for aid, artifact in filtered.items():
            for dep in artifact.get('depends_on', []):
                if dep in filtered:
                    src = self._sanitize_id(aid)
                    dst = self._sanitize_id(dep)
                    lines.append(f"    {src} --> {dst}")

        lines.append("```")
        return '\n'.join(lines)


def find_base_path() -> Path:
    """Find the base path of the PowerAgents repository."""
    base_path = Path.cwd()
    while not (base_path / ".claude").exists() and base_path.parent != base_path:
        base_path = base_path.parent

    if not (base_path / ".claude").exists():
        raise FileNotFoundError("Could not find .claude directory")

    return base_path


def main():
    parser = argparse.ArgumentParser(description="Generate dependency diagrams")
    parser.add_argument("--focus", metavar="TYPE",
                       help="Focus on artifact type: command, skill, agent")
    parser.add_argument("--artifact", metavar="ID",
                       help="Focus on specific artifact")
    parser.add_argument("--hubs", action="store_true",
                       help="Show only hub artifacts")
    parser.add_argument("--depth", type=int, default=2,
                       help="Depth for focused diagrams (default: 2)")
    parser.add_argument("--save", action="store_true",
                       help="Save to product/review/YYYY-MM-DD_dependency-graph.md")
    parser.add_argument("--output", metavar="FILE",
                       help="Output file path")

    args = parser.parse_args()

    try:
        base_path = find_base_path()
        graph_path = base_path / ".claude" / "dependency-graph.json"

        # Generate graph if needed
        if not graph_path.exists():
            import subprocess
            script_path = base_path / "scripts" / "validate_dependencies.py"
            subprocess.run([sys.executable, str(script_path), "--save-graph", "--quiet"])

        generator = DiagramGenerator(graph_path)

        # Generate appropriate diagram
        if args.artifact:
            diagram = generator.generate_focused_diagram(args.artifact, args.depth)
            title = f"# Dependency Graph: {args.artifact}"
        elif args.hubs:
            diagram = generator.generate_hubs_diagram()
            title = "# Hub Analysis: Most-Depended Artifacts"
        elif args.focus:
            diagram = generator.generate_type_diagram(args.focus)
            title = f"# {args.focus.title()}s Dependency Graph"
        else:
            diagram = generator.generate_full_diagram()
            title = "# PowerAgents Dependency Graph"

        # Build full document
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        content = f"""{title}

**Generated**: {now}

{diagram}

## Legend

- **Blue boxes**: Commands
- **Green boxes**: Skills
- **Orange boxes**: Agents
- **Red boxes**: High blast radius (≥10 dependents)
- **Arrows**: "depends on" relationship

## Usage

View this diagram:
1. **GitHub**: Renders automatically in markdown
2. **VS Code**: Install "Markdown Preview Mermaid Support" extension
3. **CLI**: Use `mmdc -i file.md -o file.png` (mermaid-cli)

## Regenerate

```bash
python scripts/generate_dependency_diagram.py --save
```
"""

        # Output
        if args.save or args.output:
            if args.output:
                output_path = Path(args.output)
            else:
                today = datetime.now().strftime("%Y-%m-%d")
                output_path = base_path / "product" / "review" / f"{today}_dependency-graph.md"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(content, encoding='utf-8')
            print(f"Diagram saved to: {output_path}")
        else:
            print(diagram)

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
