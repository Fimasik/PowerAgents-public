"""
Report Generator

Generates JSON and Markdown reports from analysis results.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .aggregator import (
    AggregatedStats,
    calculate_token_efficiency,
    calculate_session_metrics,
    get_peak_hours,
    get_top_projects
)
from .analyzer import AnalysisResult


def prepare_json_report(
    stats: AggregatedStats,
    analysis: AnalysisResult
) -> dict:
    """Prepare structured JSON report for AI analysis."""

    # Convert defaultdicts and sets to regular dicts/lists
    def convert_commands(commands: dict) -> dict:
        result = {}
        for name, data in commands.items():
            result[name] = {
                'count': data['count'],
                'projects': dict(data['projects']),
                'unique_sessions': len(data['sessions'])
            }
        return result

    def convert_agents(agents: dict) -> dict:
        result = {}
        for name, data in agents.items():
            result[name] = {
                'count': data['count'],
                'projects': dict(data['projects']),
                'unique_sessions': len(data['sessions']),
                'sample_descriptions': data['descriptions'][:5] if data['descriptions'] else []
            }
        return result

    def convert_skills(skills: dict) -> dict:
        result = {}
        for name, data in skills.items():
            result[name] = {
                'count': data['count'],
                'projects': dict(data['projects']),
                'unique_sessions': len(data['sessions'])
            }
        return result

    def convert_tools(tools: dict) -> dict:
        result = {}
        for name, data in tools.items():
            result[name] = {
                'count': data['count'],
                'projects': dict(data['projects'])
            }
        return result

    token_efficiency = calculate_token_efficiency(stats)
    session_metrics = calculate_session_metrics(stats)
    peak_hours = get_peak_hours(stats)
    top_projects = get_top_projects(stats)

    report = {
        'generated_at': datetime.now().isoformat(),
        'period': {
            'from': stats.first_session.isoformat() if stats.first_session else None,
            'to': stats.last_session.isoformat() if stats.last_session else None
        },

        'summary': {
            'total_sessions': stats.total_sessions,
            'total_messages': stats.total_messages,
            'active_days': len(stats.daily_activity),
            'projects_count': len(stats.projects),
            'session_metrics': session_metrics
        },

        'commands': {
            'usage': convert_commands(stats.commands),
            'total_invocations': sum(d['count'] for d in stats.commands.values()),
            'most_used': sorted(
                [(k, v['count']) for k, v in stats.commands.items()],
                key=lambda x: x[1],
                reverse=True
            )[:10]
        },

        'agents': {
            'usage': convert_agents(stats.agents),
            'total_invocations': sum(d['count'] for d in stats.agents.values()),
            'most_used': sorted(
                [(k, v['count']) for k, v in stats.agents.items()],
                key=lambda x: x[1],
                reverse=True
            )[:10]
        },

        'skills': {
            'usage': convert_skills(stats.skills),
            'total_invocations': sum(d['count'] for d in stats.skills.values()),
            'most_used': sorted(
                [(k, v['count']) for k, v in stats.skills.items()],
                key=lambda x: x[1],
                reverse=True
            )[:10]
        },

        'tools': {
            'usage': convert_tools(stats.tools),
            'total_invocations': sum(d['count'] for d in stats.tools.values()),
            'most_used': sorted(
                [(k, v['count']) for k, v in stats.tools.items()],
                key=lambda x: x[1],
                reverse=True
            )[:15]
        },

        'tokens': {
            'by_model': dict(stats.tokens_by_model),
            'efficiency': token_efficiency
        },

        'projects': {
            'top_projects': top_projects,
            'activity_distribution': {
                name: {
                    'sessions': data['sessions'],
                    'messages': data['messages']
                }
                for name, data in stats.projects.items()
            }
        },

        'temporal_patterns': {
            'peak_hours': peak_hours,
            'hourly_distribution': dict(stats.hourly_activity),
            'daily_activity': {
                k: dict(v) for k, v in list(stats.daily_activity.items())[-30:]
            }
        },

        'workflow_analysis': {
            'command_chains': analysis.command_chains,
            'agent_patterns': analysis.agent_chains,
            'strengths': analysis.strengths,
            'inefficiencies': [
                {
                    'type': i.type,
                    'description': i.description,
                    'occurrences': i.occurrences,
                    'impact': i.impact,
                    'recommendation': i.recommendation,
                    'examples': i.examples
                }
                for i in analysis.inefficiencies
            ]
        },

        'feature_coverage': {
            'unused_commands': analysis.unused_commands,
            'unused_agents': analysis.unused_agents,
            'unused_skills': analysis.unused_skills
        },

        'recommendations': analysis.recommendations,

        'ai_analysis_context': {
            'user_profile': {
                'experience_level': 'advanced' if stats.total_sessions > 100 else 'intermediate' if stats.total_sessions > 30 else 'beginner',
                'primary_workflow': 'development' if stats.commands.get('/doit', {}).get('count', 0) > 10 else 'exploration',
                'model_preference': max(stats.tokens_by_model.keys(), key=lambda m: stats.tokens_by_model[m]['output_tokens']) if stats.tokens_by_model else 'unknown'
            },
            'optimization_opportunities': [
                r['title'] for r in analysis.recommendations if r['priority'] == 'high'
            ],
            'key_metrics_for_improvement': {
                'cache_efficiency_target': '80%+',
                'verification_rate_target': '50%+ of dev tasks',
                'exploration_before_implementation_target': '70%+ of sessions'
            }
        }
    }

    return report


def generate_markdown_report(
    stats: AggregatedStats,
    analysis: AnalysisResult
) -> str:
    """Generate human-readable Markdown report."""

    token_efficiency = calculate_token_efficiency(stats)
    session_metrics = calculate_session_metrics(stats)
    peak_hours = get_peak_hours(stats)
    top_projects = get_top_projects(stats)

    lines = [
        '# Claude Code Usage Report',
        '',
        f'**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M")}',
        f'**Period:** {stats.first_session.strftime("%Y-%m-%d") if stats.first_session else "N/A"} → {stats.last_session.strftime("%Y-%m-%d") if stats.last_session else "N/A"}',
        '',
        '---',
        '',
        '## Summary',
        '',
        '| Metric | Value |',
        '|--------|-------|',
        f'| Total Sessions | {stats.total_sessions} |',
        f'| Total Messages | {stats.total_messages:,} |',
        f'| Active Days | {len(stats.daily_activity)} |',
        f'| Projects | {len(stats.projects)} |',
        f'| Avg Session Duration | {session_metrics.get("avg_duration_minutes", 0):.1f} min |',
        f'| Avg Messages/Session | {session_metrics.get("avg_messages_per_session", 0):.1f} |',
        '',
        '---',
        '',
        '## Commands Usage',
        '',
        '| Command | Count | Sessions |',
        '|---------|-------|----------|',
    ]

    # Commands table
    sorted_commands = sorted(
        stats.commands.items(),
        key=lambda x: x[1]['count'],
        reverse=True
    )
    for name, data in sorted_commands[:15]:
        lines.append(f'| `{name}` | {data["count"]} | {len(data["sessions"])} |')

    lines.extend([
        '',
        '---',
        '',
        '## Agents Usage',
        '',
        '| Agent | Count | Sessions |',
        '|-------|-------|----------|',
    ])

    # Agents table
    sorted_agents = sorted(
        stats.agents.items(),
        key=lambda x: x[1]['count'],
        reverse=True
    )
    for name, data in sorted_agents[:15]:
        lines.append(f'| `{name}` | {data["count"]} | {len(data["sessions"])} |')

    lines.extend([
        '',
        '---',
        '',
        '## Skills Usage',
        '',
        '| Skill | Count |',
        '|-------|-------|',
    ])

    # Skills table
    sorted_skills = sorted(
        stats.skills.items(),
        key=lambda x: x[1]['count'],
        reverse=True
    )
    for name, data in sorted_skills[:15]:
        lines.append(f'| `{name}` | {data["count"]} |')

    lines.extend([
        '',
        '---',
        '',
        '## Tools Distribution',
        '',
        '| Tool | Count |',
        '|------|-------|',
    ])

    # Tools table
    sorted_tools = sorted(
        stats.tools.items(),
        key=lambda x: x[1]['count'],
        reverse=True
    )
    for name, data in sorted_tools[:15]:
        lines.append(f'| `{name}` | {data["count"]:,} |')

    lines.extend([
        '',
        '---',
        '',
        '## Token Efficiency',
        '',
    ])

    for model, efficiency in token_efficiency.items():
        model_short = model.split('-')[1] if '-' in model else model
        lines.extend([
            f'### {model_short}',
            '',
            f'- **Cache Hit Rate:** {efficiency["cache_hit_rate"]}%',
            f'- **Total Output:** {efficiency["total_output"]:,} tokens',
            f'- **Cache Read:** {efficiency["cache_read_tokens"]:,} tokens',
            f'- **Cache Created:** {efficiency["cache_creation_tokens"]:,} tokens',
            ''
        ])

    lines.extend([
        '---',
        '',
        '## Top Projects',
        '',
        '| Project | Sessions | Messages |',
        '|---------|----------|----------|',
    ])

    for proj in top_projects[:10]:
        lines.append(f'| {proj["name"]} | {proj["sessions"]} | {proj["messages"]:,} |')

    lines.extend([
        '',
        '---',
        '',
        '## Peak Activity Hours',
        '',
        '| Hour | Sessions |',
        '|------|----------|',
    ])

    for hour_data in peak_hours:
        lines.append(f'| {hour_data["hour"]:02d}:00 | {hour_data["sessions"]} |')

    # Workflow Analysis Section
    lines.extend([
        '',
        '---',
        '',
        '## Workflow Analysis',
        '',
        '### Strengths',
        ''
    ])

    for strength in analysis.strengths:
        lines.append(f'- ✅ {strength}')

    if analysis.inefficiencies:
        lines.extend([
            '',
            '### Areas for Improvement',
            ''
        ])
        for ineff in analysis.inefficiencies:
            impact_emoji = '🔴' if ineff.impact == 'high' else '🟡' if ineff.impact == 'medium' else '🟢'
            lines.extend([
                f'#### {impact_emoji} {ineff.type}',
                '',
                f'**Issue:** {ineff.description}',
                f'**Occurrences:** {ineff.occurrences}',
                f'**Recommendation:** {ineff.recommendation}',
                ''
            ])

    # Underutilized Features
    lines.extend([
        '---',
        '',
        '## Underutilized Features',
        ''
    ])

    if analysis.unused_commands:
        lines.extend([
            '### Commands Not Used',
            ''
        ])
        for cmd, desc in list(analysis.unused_commands.items())[:10]:
            lines.append(f'- `{cmd}` - {desc}')
        lines.append('')

    if analysis.unused_agents:
        lines.extend([
            '### Agents Not Used',
            ''
        ])
        for agent, desc in list(analysis.unused_agents.items())[:10]:
            lines.append(f'- `{agent}` - {desc}')
        lines.append('')

    # Recommendations
    if analysis.recommendations:
        lines.extend([
            '---',
            '',
            '## Recommendations',
            ''
        ])

        for i, rec in enumerate(analysis.recommendations[:10], 1):
            priority_emoji = '🔴' if rec['priority'] == 'high' else '🟡' if rec['priority'] == 'medium' else '🟢'
            lines.extend([
                f'### {i}. {priority_emoji} {rec["title"]}',
                '',
                f'**Category:** {rec["category"]}',
                f'**Description:** {rec["description"]}',
                f'**Expected Impact:** {rec["impact"]}',
                ''
            ])

    # Command Chains
    if analysis.command_chains.get('chains'):
        lines.extend([
            '---',
            '',
            '## Common Command Sequences',
            '',
            '| Sequence | Count |',
            '|----------|-------|',
        ])
        for chain, count in list(analysis.command_chains['chains'].items())[:10]:
            lines.append(f'| {chain} | {count} |')

    lines.extend([
        '',
        '---',
        '',
        '*Report generated by Claude Code Usage Analyzer*'
    ])

    return '\n'.join(lines)


def save_reports(
    stats: AggregatedStats,
    analysis: AnalysisResult,
    output_dir: Path,
    base_name: str = 'claude_usage_report'
) -> tuple[Path, Path]:
    """Save both JSON and Markdown reports."""

    output_dir.mkdir(parents=True, exist_ok=True)

    # Generate JSON report
    json_report = prepare_json_report(stats, analysis)
    json_path = output_dir / f'{base_name}.json'
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(json_report, f, indent=2, ensure_ascii=False)

    # Generate Markdown report
    md_report = generate_markdown_report(stats, analysis)
    md_path = output_dir / f'{base_name}.md'
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(md_report)

    return json_path, md_path
