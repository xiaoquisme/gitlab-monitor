"""Command-line interface for GitLab Monitor."""

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console

# Load .env file if present
load_dotenv()

from .cache import load_from_cache, save_to_cache
from .client import create_client
from .fetchers import fetch_commits, fetch_merge_requests, fetch_new_projects
from .slack import send_to_slack
from .summary import DailySummary, generate_markdown, print_summary


def parse_date(date_str: str) -> datetime:
    """Parse a date string in YYYY-MM-DD format."""
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return dt.replace(tzinfo=timezone.utc)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"Invalid date format: {date_str}. Use YYYY-MM-DD.") from e


def main() -> int:
    """Main entry point for the CLI."""
    parser = argparse.ArgumentParser(
        description="Generate daily summaries for GitLab projects",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Environment variables:
  GITLAB_URL        GitLab instance URL (default: https://gitlab.com)
  GITLAB_TOKEN      Personal access token with read_api scope (required)

  Slack (choose one method):
  SLACK_TOKEN       Slack Bot/User token (xoxb-... or xoxp-...)
  SLACK_CHANNEL     Slack channel (required with SLACK_TOKEN, e.g., #general)
  -- or --
  SLACK_WEBHOOK_URL Slack incoming webhook URL

Examples:
  # Generate summary for yesterday
  gitlab-monitor

  # Generate summary for a specific date
  gitlab-monitor --date 2024-01-15

  # Output as markdown file
  gitlab-monitor --output report.md

  # Only check specific projects
  gitlab-monitor --project-id 123 --project-id 456

  # Send summary to Slack
  gitlab-monitor --slack

  # Two-step workflow (retry if Slack fails):
  gitlab-monitor --cache                    # Step 1: Fetch and cache
  gitlab-monitor --from-cache --slack       # Step 2: Send to Slack
        """,
    )

    parser.add_argument(
        "--date",
        type=parse_date,
        help="Date to generate summary for (YYYY-MM-DD). Default: yesterday",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        help="Output file path for markdown report",
    )
    parser.add_argument(
        "--project-id",
        type=int,
        action="append",
        dest="project_ids",
        help="Specific project ID(s) to monitor. Can be repeated.",
    )
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="Suppress console output (useful with --output)",
    )
    parser.add_argument(
        "--slack",
        action="store_true",
        help="Send summary to Slack (requires SLACK_WEBHOOK_URL env var)",
    )
    parser.add_argument(
        "--cache",
        action="store_true",
        help="Save fetched data to cache for later use",
    )
    parser.add_argument(
        "--from-cache",
        action="store_true",
        dest="from_cache",
        help="Load data from cache instead of fetching from GitLab",
    )

    args = parser.parse_args()
    console = Console()

    try:
        # Calculate date range
        if args.date:
            start = args.date.replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            now = datetime.now(timezone.utc)
            start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=1)

        end = start + timedelta(days=1) - timedelta(seconds=1)

        if args.from_cache:
            # Load from cache
            console.print(f"[dim]Loading from cache for {start.strftime('%Y-%m-%d')}...[/dim]")
            summary = load_from_cache(start)
            console.print("[green]Loaded from cache[/green]")
        else:
            # Fetch from GitLab
            console.print("[dim]Connecting to GitLab...[/dim]")
            gl = create_client()
            console.print(f"[green]Connected as {gl.user.username}[/green]")

            console.print(f"[dim]Fetching activities for {start.strftime('%Y-%m-%d')}...[/dim]")

            console.print("[dim]  Fetching commits...[/dim]")
            commits = fetch_commits(gl, args.project_ids, start, end)

            console.print("[dim]  Fetching merge requests...[/dim]")
            merge_requests = fetch_merge_requests(gl, args.project_ids, start, end)

            console.print("[dim]  Fetching new projects...[/dim]")
            new_projects = fetch_new_projects(gl, start, end)

            summary = DailySummary(
                date=start,
                commits=commits,
                merge_requests=merge_requests,
                new_projects=new_projects,
            )

            # Save to cache if requested
            if args.cache:
                cache_path = save_to_cache(summary)
                console.print(f"[green]Cached to {cache_path}[/green]")

        # Output
        if not args.quiet:
            print_summary(summary, console)

        if args.output:
            markdown = generate_markdown(summary)
            args.output.write_text(markdown)
            console.print(f"[green]Report saved to {args.output}[/green]")

        if args.slack:
            console.print("[dim]Sending to Slack...[/dim]")
            send_to_slack(summary)
            console.print("[green]Summary sent to Slack![/green]")

        return 0

    except ValueError as e:
        console.print(f"[red]Configuration error: {e}[/red]")
        return 1
    except KeyboardInterrupt:
        console.print("\n[yellow]Cancelled.[/yellow]")
        return 130
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        return 1


if __name__ == "__main__":
    sys.exit(main())
