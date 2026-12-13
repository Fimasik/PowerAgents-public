"""
Data Aggregator

Combines and aggregates data from multiple sessions.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from .parser import SessionData, TokenUsage


@dataclass
class AggregatedStats:
    """Aggregated statistics across all sessions."""

    # Summary
    total_sessions: int = 0
    total_messages: int = 0
    first_session: datetime = None
    last_session: datetime = None

    # Commands
    commands: dict = field(default_factory=lambda: defaultdict(lambda: {
        'count': 0,
        'projects': defaultdict(int),
        'sessions': set()
    }))

    # Agents
    agents: dict = field(default_factory=lambda: defaultdict(lambda: {
        'count': 0,
        'projects': defaultdict(int),
        'sessions': set(),
        'descriptions': []
    }))

    # Skills
    skills: dict = field(default_factory=lambda: defaultdict(lambda: {
        'count': 0,
        'projects': defaultdict(int),
        'sessions': set()
    }))

    # Tools
    tools: dict = field(default_factory=lambda: defaultdict(lambda: {
        'count': 0,
        'projects': defaultdict(int)
    }))

    # Token usage by model
    tokens_by_model: dict = field(default_factory=lambda: defaultdict(lambda: {
        'input_tokens': 0,
        'output_tokens': 0,
        'cache_read_tokens': 0,
        'cache_creation_tokens': 0
    }))

    # Projects
    projects: dict = field(default_factory=lambda: defaultdict(lambda: {
        'sessions': 0,
        'messages': 0,
        'commands': defaultdict(int),
        'agents': defaultdict(int),
        'tools': defaultdict(int),
        'total_tokens': 0
    }))

    # Hourly distribution
    hourly_activity: dict = field(default_factory=lambda: defaultdict(int))

    # Daily activity
    daily_activity: dict = field(default_factory=lambda: defaultdict(lambda: {
        'sessions': 0,
        'messages': 0,
        'tool_calls': 0
    }))

    # Session durations (in minutes)
    session_durations: list = field(default_factory=list)

    # Model usage per session
    models_per_session: list = field(default_factory=list)

    # Raw sessions for workflow analysis
    sessions: list = field(default_factory=list)


def get_project_name(full_path: str) -> str:
    """Extract readable project name from full path."""
    if not full_path:
        return "Unknown"
    parts = full_path.split('/')
    # Return last 2 parts of path for context
    return '/'.join(parts[-2:]) if len(parts) >= 2 else full_path


def aggregate_sessions(sessions: list[SessionData]) -> AggregatedStats:
    """Aggregate data from all sessions into statistics."""
    stats = AggregatedStats()
    stats.total_sessions = len(sessions)
    stats.sessions = sessions

    for session in sessions:
        # Update summary
        stats.total_messages += session.message_count

        if stats.first_session is None or session.start_time < stats.first_session:
            stats.first_session = session.start_time
        if stats.last_session is None or session.end_time > stats.last_session:
            stats.last_session = session.end_time

        project_name = get_project_name(session.project)

        # Session duration
        duration = (session.end_time - session.start_time).total_seconds() / 60
        stats.session_durations.append(duration)

        # Models used in session
        stats.models_per_session.append(list(session.models_used))

        # Hourly activity
        hour = session.start_time.hour
        stats.hourly_activity[hour] += 1

        # Daily activity
        date_str = session.start_time.strftime('%Y-%m-%d')
        stats.daily_activity[date_str]['sessions'] += 1
        stats.daily_activity[date_str]['messages'] += session.message_count
        stats.daily_activity[date_str]['tool_calls'] += len(session.tools)

        # Project stats
        stats.projects[project_name]['sessions'] += 1
        stats.projects[project_name]['messages'] += session.message_count

        # Commands
        for cmd in session.commands:
            stats.commands[cmd.name]['count'] += 1
            stats.commands[cmd.name]['projects'][project_name] += 1
            stats.commands[cmd.name]['sessions'].add(session.session_id)
            stats.projects[project_name]['commands'][cmd.name] += 1

        # Agents
        for agent in session.agents:
            stats.agents[agent.agent_type]['count'] += 1
            stats.agents[agent.agent_type]['projects'][project_name] += 1
            stats.agents[agent.agent_type]['sessions'].add(session.session_id)
            if agent.description:
                stats.agents[agent.agent_type]['descriptions'].append(agent.description)
            stats.projects[project_name]['agents'][agent.agent_type] += 1

        # Skills
        for skill in session.skills:
            stats.skills[skill.skill_name]['count'] += 1
            stats.skills[skill.skill_name]['projects'][project_name] += 1
            stats.skills[skill.skill_name]['sessions'].add(session.session_id)

        # Tools
        for tool in session.tools:
            stats.tools[tool.tool_name]['count'] += 1
            stats.tools[tool.tool_name]['projects'][project_name] += 1
            stats.projects[project_name]['tools'][tool.tool_name] += 1

        # Tokens
        for token in session.tokens:
            model = token.model or 'unknown'
            stats.tokens_by_model[model]['input_tokens'] += token.input_tokens
            stats.tokens_by_model[model]['output_tokens'] += token.output_tokens
            stats.tokens_by_model[model]['cache_read_tokens'] += token.cache_read_tokens
            stats.tokens_by_model[model]['cache_creation_tokens'] += token.cache_creation_tokens

            total = token.input_tokens + token.output_tokens
            stats.projects[project_name]['total_tokens'] += total

    return stats


def calculate_token_efficiency(stats: AggregatedStats) -> dict:
    """Calculate token efficiency metrics."""
    efficiency = {}

    for model, tokens in stats.tokens_by_model.items():
        total_input = tokens['input_tokens'] + tokens['cache_read_tokens'] + tokens['cache_creation_tokens']
        cache_hit_rate = tokens['cache_read_tokens'] / total_input if total_input > 0 else 0

        efficiency[model] = {
            'total_input': total_input,
            'total_output': tokens['output_tokens'],
            'cache_hit_rate': round(cache_hit_rate * 100, 2),
            'cache_read_tokens': tokens['cache_read_tokens'],
            'cache_creation_tokens': tokens['cache_creation_tokens']
        }

    return efficiency


def calculate_session_metrics(stats: AggregatedStats) -> dict:
    """Calculate session-level metrics."""
    if not stats.session_durations:
        return {}

    durations = stats.session_durations

    return {
        'avg_duration_minutes': round(sum(durations) / len(durations), 2),
        'max_duration_minutes': round(max(durations), 2),
        'min_duration_minutes': round(min(durations), 2),
        'median_duration_minutes': round(sorted(durations)[len(durations) // 2], 2),
        'avg_messages_per_session': round(stats.total_messages / stats.total_sessions, 2),
        'avg_tools_per_session': round(
            sum(len(s.tools) for s in stats.sessions) / len(stats.sessions), 2
        ) if stats.sessions else 0
    }


def get_peak_hours(stats: AggregatedStats, top_n: int = 5) -> list[dict]:
    """Get peak activity hours."""
    sorted_hours = sorted(
        stats.hourly_activity.items(),
        key=lambda x: x[1],
        reverse=True
    )
    return [
        {'hour': h, 'sessions': c}
        for h, c in sorted_hours[:top_n]
    ]


def get_top_projects(stats: AggregatedStats, top_n: int = 10) -> list[dict]:
    """Get most active projects."""
    sorted_projects = sorted(
        stats.projects.items(),
        key=lambda x: x[1]['sessions'],
        reverse=True
    )
    return [
        {
            'name': name,
            'sessions': data['sessions'],
            'messages': data['messages'],
            'total_tokens': data['total_tokens']
        }
        for name, data in sorted_projects[:top_n]
    ]
