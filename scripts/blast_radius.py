#!/usr/bin/env python3
"""
Blast Radius Calculator for PowerAgents

Calculates the impact of changes to artifacts by traversing the dependency graph.

Usage:
    python blast_radius.py <artifact>           # Calculate blast radius for one artifact
    python blast_radius.py --changed            # Calculate for git-changed files
    python blast_radius.py --all                # Show blast radius for all artifacts
    python blast_radius.py --hub-analysis       # Show most-depended artifacts

Examples:
    python blast_radius.py skills/cognitive-bias-detector
    python blast_radius.py --changed
    python blast_radius.py commands/doit
"""

import os
import re
import sys
import json
import subprocess
from pathlib import Path
from typing import Dict, List, Set, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime


@dataclass
class BlastRadiusResult:
    """Result of blast radius calculation."""
    artifact: str
    direct_dependents: List[str]
    transitive_dependents: List[str]
    total_impact: int
    risk_level: str  # LOW, MEDIUM, HIGH, CRITICAL
    paths: List[List[str]]  # Sample dependency paths


class BlastRadiusCalculator:
    """Calculate blast radius for PowerAgents artifacts."""

    RISK_THRESHOLDS = {
        'CRITICAL': 20,
        'HIGH': 10,
        'MEDIUM': 5,
        'LOW': 0
    }

    def __init__(self, graph_path: Path):
        self.graph_path = graph_path
        self.graph_data = self._load_graph()
        self.artifacts = self.graph_data.get('artifacts', {})

    def _load_graph(self) -> Dict:
        """Load dependency graph from JSON."""
        if not self.graph_path.exists():
            # Try to generate it
            print(f"Graph not found at {self.graph_path}, generating...", file=sys.stderr)
            base_path = self.graph_path.parent.parent
            script_path = base_path / "scripts" / "validate_dependencies.py"
            if script_path.exists():
                subprocess.run([
                    sys.executable, str(script_path),
                    "--save-graph", "--quiet"
                ], cwd=base_path)

        if not self.graph_path.exists():
            raise FileNotFoundError(f"Dependency graph not found: {self.graph_path}")

        return json.loads(self.graph_path.read_text(encoding='utf-8'))

    def calculate(self, artifact_id: str) -> BlastRadiusResult:
        """Calculate blast radius for a single artifact."""
        if artifact_id not in self.artifacts:
            # Try to find by name
            artifact_id = self._find_artifact_by_name(artifact_id)
            if not artifact_id:
                raise ValueError(f"Artifact not found: {artifact_id}")

        artifact = self.artifacts[artifact_id]
        direct = artifact.get('depended_by', [])

        # BFS to find all transitive dependents
        transitive = set()
        visited = set()
        queue = list(direct)
        paths = []  # Track some paths for debugging

        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)
            transitive.add(current)

            if current in self.artifacts:
                for dependent in self.artifacts[current].get('depended_by', []):
                    if dependent not in visited:
                        queue.append(dependent)
                        # Track path (limit to first few)
                        if len(paths) < 5:
                            paths.append([artifact_id, current, dependent])

        # Remove direct from transitive
        transitive_only = transitive - set(direct)

        total = len(transitive)
        risk = self._calculate_risk(total)

        return BlastRadiusResult(
            artifact=artifact_id,
            direct_dependents=direct,
            transitive_dependents=list(transitive_only),
            total_impact=total,
            risk_level=risk,
            paths=paths
        )

    def _find_artifact_by_name(self, name: str) -> Optional[str]:
        """Find artifact ID by name."""
        name_lower = name.lower()
        for aid, artifact in self.artifacts.items():
            if artifact.get('name', '').lower() == name_lower:
                return aid
            if aid.endswith(f'/{name_lower}'):
                return aid
        return None

    def _calculate_risk(self, impact: int) -> str:
        """Calculate risk level from impact count."""
        for level, threshold in self.RISK_THRESHOLDS.items():
            if impact >= threshold:
                return level
        return 'LOW'

    def get_changed_artifacts(self) -> List[str]:
        """Get list of changed artifacts from git status."""
        try:
            result = subprocess.run(
                ['git', 'status', '--porcelain'],
                capture_output=True, text=True,
                cwd=self.graph_path.parent.parent
            )
            changed = []
            # Do NOT strip the whole output: porcelain lines are "XY<space>path",
            # and an unstaged change starts with a space. Stripping the blob eats
            # that space off the FIRST line only, shifting its path by one char and
            # silently dropping that artifact from the report.
            for line in result.stdout.split('\n'):
                if not line.strip():
                    continue
                # Parse git status line
                status = line[:2]
                filepath = line[3:].strip()

                # Renames are reported as "old -> new"; the new path is the one
                # that exists and the one whose dependents matter.
                if ' -> ' in filepath:
                    filepath = filepath.split(' -> ', 1)[1].strip()

                # Map file path to artifact ID
                artifact_id = self._filepath_to_artifact(filepath)
                if artifact_id and artifact_id in self.artifacts:
                    changed.append(artifact_id)

            return list(set(changed))
        except Exception as e:
            print(f"Error getting git status: {e}", file=sys.stderr)
            return []

    def _filepath_to_artifact(self, filepath: str) -> Optional[str]:
        """Convert file path to artifact ID."""
        # .claude/commands/foo.md -> commands/foo
        if filepath.startswith('.claude/commands/') and filepath.endswith('.md'):
            name = Path(filepath).stem
            return f"commands/{name}"

        # .claude/skills/foo/SKILL.md          -> skills/foo
        # .claude/skills/foo/references/bar.md -> skills/foo
        # Any file under a skill directory belongs to that skill: a hub's
        # references/ files carry most of its content, so restricting this to
        # SKILL.md made the largest edits in a change invisible to the report.
        if '.claude/skills/' in filepath:
            parts = filepath.split('/')
            for i, part in enumerate(parts):
                if part == 'skills' and i + 1 < len(parts) and parts[i + 1]:
                    return f"skills/{parts[i+1]}"

        # .claude/agents/category/foo.md -> agents/category/foo
        if filepath.startswith('.claude/agents/') and filepath.endswith('.md'):
            rel_path = filepath[len('.claude/agents/'):-3]
            return f"agents/{rel_path}"

        return None

    def hub_analysis(self, top_n: int = 15) -> List[Tuple[str, int, str]]:
        """Get top N most-depended artifacts (hubs)."""
        hubs = []
        for aid, artifact in self.artifacts.items():
            count = len(artifact.get('depended_by', []))
            risk = self._calculate_risk(count)
            hubs.append((aid, count, risk))

        hubs.sort(key=lambda x: x[1], reverse=True)
        return [h for h in hubs[:top_n] if h[1] > 0]

    def generate_report(self, results: List[BlastRadiusResult]) -> str:
        """Generate markdown report for blast radius results."""
        now = datetime.now().strftime("%Y-%m-%d %H:%M")

        report = f"""## Blast Radius Analysis

**Date**: {now}
**Artifacts Analyzed**: {len(results)}

### Summary

| Risk Level | Count |
|------------|-------|
| CRITICAL (≥20) | {len([r for r in results if r.risk_level == 'CRITICAL'])} |
| HIGH (≥10) | {len([r for r in results if r.risk_level == 'HIGH'])} |
| MEDIUM (≥5) | {len([r for r in results if r.risk_level == 'MEDIUM'])} |
| LOW (<5) | {len([r for r in results if r.risk_level == 'LOW'])} |

### Blast Radius Details

"""
        # Sort by impact (highest first)
        results.sort(key=lambda r: r.total_impact, reverse=True)

        for result in results:
            report += f"""#### `{result.artifact}`

| Metric | Value |
|--------|-------|
| Risk Level | **{result.risk_level}** |
| Direct Dependents | {len(result.direct_dependents)} |
| Transitive Dependents | {len(result.transitive_dependents)} |
| **Total Impact** | **{result.total_impact}** |

"""
            if result.direct_dependents:
                report += "**Directly Affected:**\n"
                for dep in result.direct_dependents[:10]:
                    report += f"- `{dep}`\n"
                if len(result.direct_dependents) > 10:
                    report += f"- _...and {len(result.direct_dependents) - 10} more_\n"
                report += "\n"

            if result.transitive_dependents:
                report += "**Transitively Affected:**\n"
                for dep in result.transitive_dependents[:5]:
                    report += f"- `{dep}`\n"
                if len(result.transitive_dependents) > 5:
                    report += f"- _...and {len(result.transitive_dependents) - 5} more_\n"
                report += "\n"

            report += "---\n\n"

        return report

    def generate_pizdej_section(self, results: List[BlastRadiusResult]) -> str:
        """Generate compact blast radius section for /pizdej output."""
        if not results:
            return "No changed artifacts detected.\n"

        # Find highest risk
        max_risk = max(r.risk_level for r in results) if results else 'LOW'
        total_impact = sum(r.total_impact for r in results)

        output = f"""### Blast Radius Analysis

| Changed Artifact | Impact | Risk |
|------------------|--------|------|
"""
        for r in results:
            output += f"| `{r.artifact}` | {r.total_impact} artifacts | {r.risk_level} |\n"

        output += f"""
**Total potential impact**: {total_impact} artifacts
**Maximum risk level**: {max_risk}

"""
        if max_risk in ('CRITICAL', 'HIGH'):
            output += f"""**Recommendation**: Review all affected artifacts before proceeding.
Consider running `/validate-dependencies` to check for broken references.
"""

        return output


def find_base_path() -> Path:
    """Find the base path of the PowerAgents repository."""
    base_path = Path.cwd()
    while not (base_path / ".claude").exists() and base_path.parent != base_path:
        base_path = base_path.parent

    if not (base_path / ".claude").exists():
        raise FileNotFoundError("Could not find .claude directory")

    return base_path


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Calculate blast radius for PowerAgents artifacts")
    parser.add_argument("artifact", nargs="?",
                       help="Artifact ID or name to analyze")
    parser.add_argument("--changed", action="store_true",
                       help="Analyze git-changed artifacts")
    parser.add_argument("--all", action="store_true",
                       help="Show blast radius for all artifacts")
    parser.add_argument("--hub-analysis", action="store_true",
                       help="Show most-depended artifacts")
    parser.add_argument("--pizdej", action="store_true",
                       help="Output compact format for /pizdej integration")
    parser.add_argument("--json", action="store_true",
                       help="Output as JSON")
    parser.add_argument("--save", action="store_true",
                       help="Save report to product/review/")

    args = parser.parse_args()

    try:
        base_path = find_base_path()
        graph_path = base_path / ".claude" / "dependency-graph.json"
        calculator = BlastRadiusCalculator(graph_path)

        results = []

        if args.hub_analysis:
            hubs = calculator.hub_analysis()
            if args.json:
                print(json.dumps(hubs, indent=2))
            else:
                print("## Hub Analysis (Most-Depended Artifacts)\n")
                print("| Artifact | Dependents | Risk |")
                print("|----------|------------|------|")
                for aid, count, risk in hubs:
                    print(f"| `{aid}` | {count} | {risk} |")
            return

        if args.changed:
            changed = calculator.get_changed_artifacts()
            if not changed:
                print("No changed PowerAgents artifacts detected.")
                return
            for artifact_id in changed:
                results.append(calculator.calculate(artifact_id))

        elif args.all:
            for artifact_id in calculator.artifacts:
                result = calculator.calculate(artifact_id)
                if result.total_impact > 0:
                    results.append(result)

        elif args.artifact:
            results.append(calculator.calculate(args.artifact))

        else:
            parser.print_help()
            return

        # Output
        if args.json:
            output = [{
                'artifact': r.artifact,
                'direct_dependents': r.direct_dependents,
                'transitive_dependents': r.transitive_dependents,
                'total_impact': r.total_impact,
                'risk_level': r.risk_level
            } for r in results]
            print(json.dumps(output, indent=2))

        elif args.pizdej:
            print(calculator.generate_pizdej_section(results))

        else:
            report = calculator.generate_report(results)
            print(report)

            if args.save:
                date_str = datetime.now().strftime("%Y-%m-%d")
                report_path = base_path / "product" / "review" / f"{date_str}_blast-radius.md"
                report_path.parent.mkdir(parents=True, exist_ok=True)
                report_path.write_text(report, encoding='utf-8')
                print(f"\nReport saved to: {report_path}")

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
