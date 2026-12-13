"""
JSONL Session Parser

Parses Claude Code session files and extracts structured data.
"""

import json
import re
from pathlib import Path
from typing import Any, Generator
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class CommandUsage:
    """Represents a command invocation."""
    name: str
    args: str
    timestamp: datetime
    session_id: str
    project: str


@dataclass
class AgentUsage:
    """Represents an agent invocation via Task tool."""
    agent_type: str
    prompt: str
    timestamp: datetime
    session_id: str
    project: str
    description: str = ""


@dataclass
class SkillUsage:
    """Represents a skill invocation."""
    skill_name: str
    args: str
    timestamp: datetime
    session_id: str
    project: str


@dataclass
class ToolUsage:
    """Represents any tool invocation."""
    tool_name: str
    timestamp: datetime
    session_id: str
    project: str
    input_data: dict = field(default_factory=dict)


@dataclass
class TokenUsage:
    """Token consumption data."""
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0
    model: str = ""
    timestamp: datetime = None
    session_id: str = ""
    project: str = ""


@dataclass
class SessionData:
    """Aggregated data from a single session."""
    session_id: str
    project: str
    slug: str
    start_time: datetime
    end_time: datetime
    message_count: int = 0
    commands: list = field(default_factory=list)
    agents: list = field(default_factory=list)
    skills: list = field(default_factory=list)
    tools: list = field(default_factory=list)
    tokens: list = field(default_factory=list)
    models_used: set = field(default_factory=set)


def parse_timestamp(ts: Any) -> datetime | None:
    """Parse timestamp from various formats."""
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        # Milliseconds since epoch
        return datetime.fromtimestamp(ts / 1000)
    if isinstance(ts, str):
        # ISO format
        try:
            return datetime.fromisoformat(ts.replace('Z', '+00:00'))
        except ValueError:
            return None
    return None


def extract_command_from_content(content: str) -> tuple[str, str] | None:
    """Extract command name and args from message content."""
    if not content or '<command-name>' not in content:
        return None

    name_match = re.search(r'<command-name>(/[\w-]+)</command-name>', content)
    args_match = re.search(r'<command-args>(.*?)</command-args>', content, re.DOTALL)

    if name_match:
        name = name_match.group(1)
        args = args_match.group(1).strip() if args_match else ""
        return (name, args)
    return None


def extract_tool_calls_from_content(content: list) -> list[dict]:
    """Extract tool_use blocks from assistant message content."""
    if not isinstance(content, list):
        return []

    tools = []
    for item in content:
        if isinstance(item, dict) and item.get('type') == 'tool_use':
            tools.append({
                'id': item.get('id', ''),
                'name': item.get('name', ''),
                'input': item.get('input', {})
            })
    return tools


def parse_session_file(file_path: Path) -> SessionData | None:
    """Parse a single session JSONL file."""
    messages = []
    session_id = None
    project = None
    slug = None

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                    messages.append(msg)

                    # Extract session metadata
                    if session_id is None and 'sessionId' in msg:
                        session_id = msg['sessionId']
                    if project is None and 'cwd' in msg:
                        project = msg['cwd']
                    if slug is None and 'slug' in msg:
                        slug = msg['slug']
                except json.JSONDecodeError:
                    continue
    except Exception as e:
        return None

    if not messages or not session_id:
        return None

    # Extract timestamps
    timestamps = [parse_timestamp(m.get('timestamp')) for m in messages]
    timestamps = [t for t in timestamps if t is not None]

    if not timestamps:
        return None

    session = SessionData(
        session_id=session_id,
        project=project or '',
        slug=slug or '',
        start_time=min(timestamps),
        end_time=max(timestamps),
        message_count=len(messages)
    )

    # Process each message
    for msg in messages:
        ts = parse_timestamp(msg.get('timestamp'))
        msg_type = msg.get('type', '')

        # Extract commands from user messages
        if msg_type == 'user':
            message_content = msg.get('message', {})
            content = message_content.get('content', '')
            if isinstance(content, str):
                cmd = extract_command_from_content(content)
                if cmd:
                    session.commands.append(CommandUsage(
                        name=cmd[0],
                        args=cmd[1],
                        timestamp=ts,
                        session_id=session_id,
                        project=project or ''
                    ))

        # Extract tool calls from assistant messages
        if msg_type == 'assistant':
            message_data = msg.get('message', {})
            content = message_data.get('content', [])
            model = message_data.get('model', '')

            if model:
                session.models_used.add(model)

            # Extract token usage
            usage = message_data.get('usage', {})
            if usage:
                session.tokens.append(TokenUsage(
                    input_tokens=usage.get('input_tokens', 0),
                    output_tokens=usage.get('output_tokens', 0),
                    cache_read_tokens=usage.get('cache_read_input_tokens', 0),
                    cache_creation_tokens=usage.get('cache_creation_input_tokens', 0),
                    model=model,
                    timestamp=ts,
                    session_id=session_id,
                    project=project or ''
                ))

            # Extract tool calls
            tools = extract_tool_calls_from_content(content)
            for tool in tools:
                tool_name = tool['name']
                tool_input = tool['input']

                # Track all tools
                session.tools.append(ToolUsage(
                    tool_name=tool_name,
                    timestamp=ts,
                    session_id=session_id,
                    project=project or '',
                    input_data=tool_input
                ))

                # Specifically track Task (agents)
                if tool_name == 'Task':
                    agent_type = tool_input.get('subagent_type', '')
                    if agent_type:
                        session.agents.append(AgentUsage(
                            agent_type=agent_type,
                            prompt=tool_input.get('prompt', '')[:200],  # Truncate
                            timestamp=ts,
                            session_id=session_id,
                            project=project or '',
                            description=tool_input.get('description', '')
                        ))

                # Specifically track Skill
                if tool_name == 'Skill':
                    skill_name = tool_input.get('skill', '')
                    if skill_name:
                        session.skills.append(SkillUsage(
                            skill_name=skill_name,
                            args=tool_input.get('args', ''),
                            timestamp=ts,
                            session_id=session_id,
                            project=project or ''
                        ))

    return session


def find_session_files(claude_dir: Path) -> Generator[Path, None, None]:
    """Find all session JSONL files in Claude data directory."""
    projects_dir = claude_dir / 'projects'
    if not projects_dir.exists():
        return

    for project_dir in projects_dir.iterdir():
        if project_dir.is_dir():
            for jsonl_file in project_dir.glob('*.jsonl'):
                # Skip agent files (sub-agent transcripts)
                if not jsonl_file.name.startswith('agent-'):
                    yield jsonl_file


def parse_all_sessions(claude_dir: Path) -> list[SessionData]:
    """Parse all session files in the Claude data directory."""
    sessions = []
    for file_path in find_session_files(claude_dir):
        session = parse_session_file(file_path)
        if session:
            sessions.append(session)
    return sessions


def load_stats_cache(claude_dir: Path) -> dict | None:
    """Load pre-computed statistics from stats-cache.json."""
    cache_file = claude_dir / 'stats-cache.json'
    if not cache_file.exists():
        return None

    try:
        with open(cache_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None
