#!/usr/bin/env python3
"""
Claude Code Usage Statistics Analyzer

Analyzes Claude Code session data and generates comprehensive usage reports
for AI-driven recommendations and workflow optimization.

Usage:
    python analyze_claude_usage.py [OPTIONS]

Options:
    --output-dir DIR    Directory for output files (default: ./reports)
    --claude-dir DIR    Claude data directory (default: ~/.claude)
    --from-date DATE    Start date for analysis (YYYY-MM-DD)
    --to-date DATE      End date for analysis (YYYY-MM-DD)
    --last-days N       Analyze only last N days
    --verbose           Show detailed progress
    --help              Show this help message
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add parent directory to path for imports
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir))

from claude_stats.parser import parse_all_sessions, load_stats_cache
from claude_stats.aggregator import aggregate_sessions
from claude_stats.analyzer import analyze
from claude_stats.reporter import save_reports


def main():
    parser = argparse.ArgumentParser(
        description='Analyze Claude Code usage statistics',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python analyze_claude_usage.py
    python analyze_claude_usage.py --from-date 2025-12-01
    python analyze_claude_usage.py --last-days 7
    python analyze_claude_usage.py --from-date 2025-12-01 --to-date 2025-12-15
    python analyze_claude_usage.py --output-dir ./my-reports --verbose
        """
    )

    parser.add_argument(
        '--output-dir',
        type=Path,
        default=Path('./reports'),
        help='Directory for output files (default: ./reports)'
    )

    parser.add_argument(
        '--claude-dir',
        type=Path,
        default=Path.home() / '.claude',
        help='Claude data directory (default: ~/.claude)'
    )

    parser.add_argument(
        '--from-date',
        type=str,
        default=None,
        help='Start date for analysis (YYYY-MM-DD format)'
    )

    parser.add_argument(
        '--to-date',
        type=str,
        default=None,
        help='End date for analysis (YYYY-MM-DD format)'
    )

    parser.add_argument(
        '--last-days',
        type=int,
        default=None,
        help='Analyze only last N days (e.g., --last-days 7)'
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Show detailed progress'
    )

    args = parser.parse_args()

    # Parse date filters
    from_date = None
    to_date = None

    if args.last_days:
        from_date = datetime.now() - timedelta(days=args.last_days)
        to_date = datetime.now()
    else:
        if args.from_date:
            try:
                from_date = datetime.strptime(args.from_date, '%Y-%m-%d')
            except ValueError:
                print(f"Error: Invalid date format for --from-date: {args.from_date}")
                print("Use YYYY-MM-DD format (e.g., 2025-12-01)")
                sys.exit(1)

        if args.to_date:
            try:
                to_date = datetime.strptime(args.to_date, '%Y-%m-%d')
                # Include the entire end date
                to_date = to_date.replace(hour=23, minute=59, second=59)
            except ValueError:
                print(f"Error: Invalid date format for --to-date: {args.to_date}")
                print("Use YYYY-MM-DD format (e.g., 2025-12-15)")
                sys.exit(1)

    # Validate Claude directory
    if not args.claude_dir.exists():
        print(f"Error: Claude directory not found: {args.claude_dir}")
        sys.exit(1)

    projects_dir = args.claude_dir / 'projects'
    if not projects_dir.exists():
        print(f"Error: Projects directory not found: {projects_dir}")
        sys.exit(1)

    print("=" * 60)
    print("Claude Code Usage Statistics Analyzer")
    print("=" * 60)
    print()

    # Show date filter info
    if from_date or to_date:
        date_range = []
        if from_date:
            date_range.append(f"from {from_date.strftime('%Y-%m-%d')}")
        if to_date:
            date_range.append(f"to {to_date.strftime('%Y-%m-%d')}")
        print(f"📅 Date filter: {' '.join(date_range)}")
        print()

    # Step 1: Parse sessions
    if args.verbose:
        print(f"[1/4] Scanning sessions in {projects_dir}...")

    sessions = parse_all_sessions(args.claude_dir)

    if not sessions:
        print("Error: No sessions found to analyze")
        sys.exit(1)

    total_sessions = len(sessions)

    # Filter sessions by date
    if from_date or to_date:
        filtered_sessions = []
        for session in sessions:
            # Make session times timezone-naive for comparison
            session_start = session.start_time.replace(tzinfo=None) if session.start_time.tzinfo else session.start_time

            if from_date and session_start < from_date:
                continue
            if to_date and session_start > to_date:
                continue
            filtered_sessions.append(session)

        sessions = filtered_sessions
        print(f"✓ Found {total_sessions} total sessions, {len(sessions)} in date range")

        if not sessions:
            print("Error: No sessions found in the specified date range")
            sys.exit(1)
    else:
        print(f"✓ Found {len(sessions)} sessions")

    # Step 2: Load pre-computed stats (optional enhancement)
    stats_cache = load_stats_cache(args.claude_dir)
    if stats_cache and args.verbose:
        print(f"  (Stats cache loaded: {stats_cache.get('totalSessions', 0)} sessions tracked)")

    # Step 3: Aggregate data
    if args.verbose:
        print("[2/4] Aggregating session data...")

    aggregated = aggregate_sessions(sessions)

    print(f"✓ Aggregated {aggregated.total_messages:,} messages")
    print(f"  - {len(aggregated.commands)} unique commands")
    print(f"  - {len(aggregated.agents)} unique agents")
    print(f"  - {len(aggregated.skills)} unique skills")
    print(f"  - {len(aggregated.tools)} unique tools")
    print(f"  - {len(aggregated.projects)} projects")

    # Step 4: Analyze patterns
    if args.verbose:
        print("[3/4] Analyzing workflow patterns...")

    analysis = analyze(aggregated)

    print(f"✓ Analysis complete")
    print(f"  - {len(analysis.strengths)} strengths identified")
    print(f"  - {len(analysis.inefficiencies)} inefficiencies detected")
    print(f"  - {len(analysis.recommendations)} recommendations generated")

    # Step 5: Generate reports
    if args.verbose:
        print(f"[4/4] Generating reports in {args.output_dir}...")

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    base_name = f'claude_usage_report_{timestamp}'

    json_path, md_path = save_reports(
        aggregated,
        analysis,
        args.output_dir,
        base_name
    )

    print()
    print("=" * 60)
    print("Reports Generated Successfully!")
    print("=" * 60)
    print()
    print(f"📊 JSON Report (for AI analysis):")
    print(f"   {json_path}")
    print()
    print(f"📝 Markdown Report (human-readable):")
    print(f"   {md_path}")
    print()

    # Quick summary
    print("Quick Stats:")
    print(f"  • Sessions: {aggregated.total_sessions}")
    print(f"  • Messages: {aggregated.total_messages:,}")

    if aggregated.commands:
        top_cmd = max(aggregated.commands.items(), key=lambda x: x[1]['count'])
        print(f"  • Top Command: {top_cmd[0]} ({top_cmd[1]['count']} uses)")

    if aggregated.agents:
        top_agent = max(aggregated.agents.items(), key=lambda x: x[1]['count'])
        print(f"  • Top Agent: {top_agent[0]} ({top_agent[1]['count']} uses)")

    if analysis.inefficiencies:
        high_impact = [i for i in analysis.inefficiencies if i.impact == 'high']
        if high_impact:
            print(f"  • ⚠️  {len(high_impact)} high-impact issues to address")

    print()
    print("Next steps:")
    print("  1. Review the Markdown report for human insights")
    print("  2. Pass the JSON report to AI for deep analysis")
    print("  3. Implement top recommendations")


if __name__ == '__main__':
    main()
