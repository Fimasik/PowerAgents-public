"""
Deep Workflow Analyzer

Detects patterns, inefficiencies, and provides recommendations.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from .aggregator import AggregatedStats, get_project_name
from .parser import SessionData


# Known available features in PowerAgents
AVAILABLE_COMMANDS = {
    # Core development
    '/do': 'Intent router - single entry point for all tasks',
    '/develop-feature': 'Full development cycle with Quality Gates',
    '/doit': 'Execute task with verification',
    '/fixit': 'Fix multiple bugs from list',
    '/create-prd': 'Create JTBD-format task file',
    '/think': 'Task refinement via Socratic dialogue',

    # Code quality
    '/review-code': 'Structured code review',
    '/design-to-code': 'Translate designs to accessible code',
    '/init-design-system': 'Generate DESIGN_SYSTEM.md',
    '/landing-page': 'Generate landing pages',

    # Research & AJTBD
    '/research': 'Structured research with bias audit',
    '/interview': 'AJTBD interviews (real or practice)',
    '/simulate-user': 'Practice with AI persona',
    '/job-graph': 'Synthesize job graph from interviews',
    '/research-segment': 'Generate AJTBD hypotheses',
    '/segment-b2c': 'Select top 5 B2C segments',
    '/segment-b2b': 'Select top 5 B2B segments',
    '/validate-campaign': 'Validate marketing campaigns',

    # Analytics
    '/init-analytics': 'Initialize product analytics',
    '/add-event': 'Add analytics event',
    '/init-marketing-analytics': 'Setup ad platform pixels',

    # Verification & learning
    '/verify': 'Metacognitive verification',
    '/challenge': 'Devil\'s advocate analysis',
    '/resolve-tradeoff': 'TRIZ-based trade-off resolution',
    '/bias-check': 'Detect cognitive biases',
    '/learn': 'Learn from successes/failures',
    '/pizdej': 'Self-honesty check',
    '/retro': 'Post-task retrospective',

    # Git
    '/commit-msg': 'Generate commit message'
}

AVAILABLE_AGENTS = {
    # Development (7 agents)
    'fullstack-developer': 'Feature implementation',
    'code-reviewer': 'Code review and security',
    'tester': 'Test writing',
    'refactor-specialist': 'Code refactoring',
    'frontend-designer': 'Design to code and design systems',
    'bug-fixer': 'Debugging',
    'design-guide-analyzer': 'Design guide analysis',

    # Research (8 agents)
    'market-analyst': 'Market research',
    'tech-researcher': 'Technology evaluation',
    'product-researcher': 'Product research',
    'ajtbd-interviewer': 'AJTBD user interviews',
    'persona-simulator': 'Practice interview personas',
    'job-graph-analyst': 'Job graph synthesis',
    'hypothesis-generator': 'AJTBD hypothesis generation',
    'segment-strategist': 'B2C/B2B segment selection',

    # Product (1 agent)
    'product-manager': 'Requirements and planning',

    # Marketing (1 agent)
    'content-strategist': 'Content strategy',

    # Documentation (1 agent)
    'technical-writer': 'Documentation',

    # Quality (3 agents)
    'devils-advocate': 'Critical analysis',
    'verification-agent': 'Verification',
    'spec-reviewer': 'Specification compliance review',

    # Built-in
    'Explore': 'Codebase exploration',
    'Plan': 'Implementation planning',
    'claude-code-guide': 'Claude Code documentation'
}

AVAILABLE_SKILLS = {
    # Development knowledge
    'typescript-patterns': 'TypeScript best practices',
    'security-checklist': 'Security review',
    'design-system-knowledge': 'UI guidelines',
    'dev-rules-knowledge': 'Development rules',
    'systematic-debugging': '4-phase debugging methodology',
    'trace-data-flow': 'Data flow tracing',
    'using-git-worktrees': 'Git worktree isolation',
    'common-patterns': 'Common patterns shared across agents',

    # Design & landing pages
    'minimalist-landing-page': 'Landing page design',
    'landing-page-anti-patterns': 'AI slop prevention',
    'landing-page-copy-ajtbd': 'AJTBD-based copy',

    # Research & AJTBD
    'research-methodology': 'Research frameworks',
    'ajtbd-methodology': 'AJTBD framework',
    'ajtbd-interview-guide': 'Interview scripts',
    'job-graph-template': 'Job graph structure',
    'research-segment-methodology': 'Hypothesis generation',
    'segment-selection-methodology': 'Segment analysis',

    # Analytics
    'analytics-methodology': 'Product analytics design',
    'analytics-events': 'Event taxonomy',
    'analytics-implementation': 'Analytics code patterns',
    'marketing-analytics': 'Ad platform tracking',

    # Metacognitive
    'cognitive-bias-detector': 'Bias detection',
    'metacognitive-checklist': 'Self-verification',
    'contradiction-resolver': 'Trade-off resolution',
    'bottleneck-analysis': 'Workflow optimization',
    'lessons-learned': 'Pattern extraction',
    'self-honesty-check': 'Multi-Perspective verification',
    'prompt-refinement': 'Socratic task clarification',
    'pre-task-checklist': 'Pre-development verification',
    'intent-confirmation': 'User confirmation workflow',
    'mode-gates': 'Phase transition checkpoints',
    'session-journal': 'Session tracking and context preservation',
    'explain-mode': 'Transparency mode (WHAT/WHY/NEXT/MODE)',

    # Templates
    'prd-template': 'JTBD task format',
    'research-report-template': 'Research report format',
    'research-templates': 'SWOT, Porter\'s frameworks',
    'lessons-templates': 'Patterns, rules, post-mortems',
    'code-review-report-template': 'Code review format',
    'feature-spec-template': 'Feature specification',
    'design-implementation-template': 'Design to code report',
    'summary-report-template': 'Task completion summary',
    'design-system-template': 'DESIGN_SYSTEM.md structure',
    'design-system-skill-template': 'Project-specific design skill',
    'executed-prd-template': '/doit task logs',
    'campaign-results-template': 'Campaign validation'
}


@dataclass
class WorkflowPattern:
    """Detected workflow pattern."""
    name: str
    description: str
    frequency: int
    sessions: list
    efficiency_score: float  # 0-100


@dataclass
class Inefficiency:
    """Detected inefficiency."""
    type: str
    description: str
    occurrences: int
    impact: str  # low, medium, high
    recommendation: str
    examples: list = field(default_factory=list)


@dataclass
class AnalysisResult:
    """Complete analysis results."""

    # Workflow patterns
    patterns: list[WorkflowPattern] = field(default_factory=list)

    # Inefficiencies
    inefficiencies: list[Inefficiency] = field(default_factory=list)

    # Underutilized features
    unused_commands: dict = field(default_factory=dict)
    unused_agents: dict = field(default_factory=dict)
    unused_skills: dict = field(default_factory=dict)

    # Strengths
    strengths: list[str] = field(default_factory=list)

    # Recommendations
    recommendations: list[dict] = field(default_factory=list)

    # Workflow chains
    command_chains: dict = field(default_factory=dict)
    agent_chains: dict = field(default_factory=dict)


def analyze_command_chains(sessions: list[SessionData]) -> dict:
    """Analyze sequences of commands within sessions."""
    chains = defaultdict(int)
    command_transitions = defaultdict(lambda: defaultdict(int))

    for session in sessions:
        commands = sorted(session.commands, key=lambda c: c.timestamp)
        cmd_names = [c.name for c in commands]

        # Track individual transitions
        for i in range(len(cmd_names) - 1):
            command_transitions[cmd_names[i]][cmd_names[i + 1]] += 1

        # Track full chains (up to 3 commands)
        for i in range(len(cmd_names)):
            for length in range(2, min(4, len(cmd_names) - i + 1)):
                chain = ' → '.join(cmd_names[i:i + length])
                chains[chain] += 1

    return {
        'chains': dict(sorted(chains.items(), key=lambda x: x[1], reverse=True)[:20]),
        'transitions': {k: dict(v) for k, v in command_transitions.items()}
    }


def analyze_agent_usage_patterns(sessions: list[SessionData]) -> dict:
    """Analyze agent usage patterns."""
    patterns = {
        'explore_before_implement': 0,
        'plan_before_implement': 0,
        'repeated_exploration': 0,
        'direct_implementation': 0
    }

    repeated_explore_sessions = []

    for session in sessions:
        agents = sorted(session.agents, key=lambda a: a.timestamp)
        agent_types = [a.agent_type for a in agents]

        # Count Explore calls
        explore_count = agent_types.count('Explore')
        if explore_count >= 3:
            patterns['repeated_exploration'] += 1
            repeated_explore_sessions.append(session.slug)

        # Check for Explore before implementation
        if 'Explore' in agent_types:
            explore_idx = agent_types.index('Explore')
            impl_agents = ['fullstack-developer', 'code-reviewer', 'tester', 'bug-fixer']
            for impl in impl_agents:
                if impl in agent_types:
                    impl_idx = agent_types.index(impl)
                    if explore_idx < impl_idx:
                        patterns['explore_before_implement'] += 1
                        break

        # Check for Plan usage
        if 'Plan' in agent_types:
            patterns['plan_before_implement'] += 1

        # Check for direct implementation (no exploration)
        if any(a in agent_types for a in ['fullstack-developer', 'bug-fixer']):
            if 'Explore' not in agent_types and 'Plan' not in agent_types:
                patterns['direct_implementation'] += 1

    return {
        'patterns': patterns,
        'repeated_explore_sessions': repeated_explore_sessions[:10]
    }


def detect_underutilized_features(stats: AggregatedStats) -> dict:
    """Detect features that are available but not used."""
    used_commands = set(stats.commands.keys())
    used_agents = set(stats.agents.keys())
    used_skills = set(stats.skills.keys())

    # Normalize skill names (remove PowerAgents: prefix)
    normalized_skills = set()
    for skill in used_skills:
        if ':' in skill:
            normalized_skills.add(skill.split(':')[1])
        normalized_skills.add(skill)

    unused_commands = {
        cmd: desc for cmd, desc in AVAILABLE_COMMANDS.items()
        if cmd not in used_commands
    }

    unused_agents = {
        agent: desc for agent, desc in AVAILABLE_AGENTS.items()
        if agent not in used_agents
    }

    unused_skills = {
        skill: desc for skill, desc in AVAILABLE_SKILLS.items()
        if skill not in normalized_skills
    }

    return {
        'unused_commands': unused_commands,
        'unused_agents': unused_agents,
        'unused_skills': unused_skills,
        'command_coverage': round(len(used_commands) / len(AVAILABLE_COMMANDS) * 100, 1),
        'agent_coverage': round(len(used_agents) / len(AVAILABLE_AGENTS) * 100, 1),
        'skill_coverage': round(len(normalized_skills & set(AVAILABLE_SKILLS.keys())) / len(AVAILABLE_SKILLS) * 100, 1)
    }


def detect_inefficiencies(stats: AggregatedStats) -> list[Inefficiency]:
    """Detect workflow inefficiencies."""
    inefficiencies = []

    # 1. Repeated exploration
    agent_patterns = analyze_agent_usage_patterns(stats.sessions)
    if agent_patterns['patterns']['repeated_exploration'] > 0:
        inefficiencies.append(Inefficiency(
            type='repeated_exploration',
            description='Explore agent called 3+ times in a single session',
            occurrences=agent_patterns['patterns']['repeated_exploration'],
            impact='medium',
            recommendation='Consider using more specific prompts or breaking complex tasks into separate sessions',
            examples=agent_patterns['repeated_explore_sessions']
        ))

    # 2. Direct implementation without exploration
    if agent_patterns['patterns']['direct_implementation'] > 5:
        inefficiencies.append(Inefficiency(
            type='missing_exploration',
            description='Implementation started without prior exploration',
            occurrences=agent_patterns['patterns']['direct_implementation'],
            impact='medium',
            recommendation='Use Explore agent first to understand codebase before implementing changes'
        ))

    # 3. Low cache hit rate
    for model, tokens in stats.tokens_by_model.items():
        total_input = tokens['input_tokens'] + tokens['cache_read_tokens'] + tokens['cache_creation_tokens']
        if total_input > 0:
            cache_hit_rate = tokens['cache_read_tokens'] / total_input
            if cache_hit_rate < 0.5:  # Less than 50% cache hits
                inefficiencies.append(Inefficiency(
                    type='low_cache_efficiency',
                    description=f'Low cache hit rate for {model}: {round(cache_hit_rate * 100, 1)}%',
                    occurrences=1,
                    impact='high',
                    recommendation='Try to maintain context continuity within sessions for better caching'
                ))

    # 4. Underutilized verification
    verify_count = stats.commands.get('/verify', {}).get('count', 0)
    develop_count = stats.commands.get('/develop-feature', {}).get('count', 0)
    doit_count = stats.commands.get('/doit', {}).get('count', 0)

    total_dev_commands = develop_count + doit_count
    if total_dev_commands > 0 and verify_count / total_dev_commands < 0.3:
        inefficiencies.append(Inefficiency(
            type='underutilized_verification',
            description=f'Only {verify_count} verifications for {total_dev_commands} development commands',
            occurrences=total_dev_commands - verify_count,
            impact='medium',
            recommendation='Use /verify after completing tasks to ensure quality'
        ))

    # 5. No bias checks in research
    research_count = stats.commands.get('/research', {}).get('count', 0)
    bias_count = stats.commands.get('/bias-check', {}).get('count', 0)

    if research_count > 0 and bias_count == 0:
        inefficiencies.append(Inefficiency(
            type='missing_bias_check',
            description=f'{research_count} research sessions without bias checks',
            occurrences=research_count,
            impact='low',
            recommendation='Use /bias-check after research to identify cognitive biases'
        ))

    return inefficiencies


def identify_strengths(stats: AggregatedStats) -> list[str]:
    """Identify workflow strengths."""
    strengths = []

    # High cache efficiency
    for model, tokens in stats.tokens_by_model.items():
        total_input = tokens['input_tokens'] + tokens['cache_read_tokens'] + tokens['cache_creation_tokens']
        if total_input > 0:
            cache_hit_rate = tokens['cache_read_tokens'] / total_input
            if cache_hit_rate > 0.8:
                strengths.append(f'Excellent cache efficiency ({round(cache_hit_rate * 100, 1)}%) for {model}')

    # Regular use of structured commands
    structured_commands = ['/develop-feature', '/create-prd', '/doit']
    structured_usage = sum(stats.commands.get(cmd, {}).get('count', 0) for cmd in structured_commands)
    if structured_usage > 10:
        strengths.append(f'Consistent use of structured development workflows ({structured_usage} uses)')

    # Good exploration habits
    explore_count = stats.agents.get('Explore', {}).get('count', 0)
    if explore_count > 20:
        strengths.append(f'Thorough codebase exploration before implementation ({explore_count} explorations)')

    # Multi-project experience
    if len(stats.projects) > 3:
        strengths.append(f'Experience across multiple projects ({len(stats.projects)} projects)')

    # Regular sessions
    if stats.total_sessions > 100:
        strengths.append(f'High engagement with Claude Code ({stats.total_sessions} sessions)')

    return strengths


def generate_recommendations(
    stats: AggregatedStats,
    inefficiencies: list[Inefficiency],
    underutilized: dict
) -> list[dict]:
    """Generate actionable recommendations."""
    recommendations = []

    # Priority 1: Address high-impact inefficiencies
    for ineff in inefficiencies:
        if ineff.impact == 'high':
            recommendations.append({
                'priority': 'high',
                'category': 'efficiency',
                'title': f'Address {ineff.type}',
                'description': ineff.recommendation,
                'impact': 'Significant token and time savings'
            })

    # Priority 2: Underutilized high-value features
    high_value_commands = ['/verify', '/challenge', '/learn']
    for cmd in high_value_commands:
        if cmd in underutilized['unused_commands']:
            recommendations.append({
                'priority': 'medium',
                'category': 'feature_adoption',
                'title': f'Start using {cmd}',
                'description': underutilized['unused_commands'][cmd],
                'impact': 'Improved quality assurance'
            })

    # Priority 3: Workflow optimization
    agent_patterns = analyze_agent_usage_patterns(stats.sessions)
    if agent_patterns['patterns']['plan_before_implement'] < stats.total_sessions * 0.2:
        recommendations.append({
            'priority': 'medium',
            'category': 'workflow',
            'title': 'Use Plan agent more often',
            'description': 'Plan agent helps design implementation approach before coding',
            'impact': 'Fewer iterations and better architecture'
        })

    # Priority 4: Skill utilization
    if underutilized['skill_coverage'] < 50:
        recommendations.append({
            'priority': 'low',
            'category': 'feature_adoption',
            'title': 'Explore more skills',
            'description': f'Only {underutilized["skill_coverage"]}% of available skills used',
            'impact': 'Access to specialized knowledge and patterns'
        })

    return recommendations


def analyze(stats: AggregatedStats) -> AnalysisResult:
    """Perform complete workflow analysis."""
    result = AnalysisResult()

    # Analyze command chains
    result.command_chains = analyze_command_chains(stats.sessions)

    # Analyze agent patterns
    result.agent_chains = analyze_agent_usage_patterns(stats.sessions)

    # Detect underutilized features
    underutilized = detect_underutilized_features(stats)
    result.unused_commands = underutilized['unused_commands']
    result.unused_agents = underutilized['unused_agents']
    result.unused_skills = underutilized['unused_skills']

    # Detect inefficiencies
    result.inefficiencies = detect_inefficiencies(stats)

    # Identify strengths
    result.strengths = identify_strengths(stats)

    # Generate recommendations
    result.recommendations = generate_recommendations(
        stats,
        result.inefficiencies,
        underutilized
    )

    return result
