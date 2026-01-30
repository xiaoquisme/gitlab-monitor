"""Generate summary reports from GitLab activities."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .fetchers import CommitInfo, MergeRequestInfo, ProjectInfo


@dataclass
class DailySummary:
    """Daily activity summary."""

    date: datetime
    commits: list[CommitInfo]
    merge_requests: list[MergeRequestInfo]
    new_projects: list[ProjectInfo]

    @property
    def total_commits(self) -> int:
        return len(self.commits)

    @property
    def total_merge_requests(self) -> int:
        return len(self.merge_requests)

    @property
    def merged_count(self) -> int:
        return sum(1 for mr in self.merge_requests if mr.state == "merged")

    @property
    def opened_count(self) -> int:
        return sum(1 for mr in self.merge_requests if mr.state == "opened")

    @property
    def commits_by_project(self) -> dict[str, list[CommitInfo]]:
        result = defaultdict(list)
        for commit in self.commits:
            result[commit.project_name].append(commit)
        return dict(result)

    @property
    def merge_requests_by_project(self) -> dict[str, list[MergeRequestInfo]]:
        result = defaultdict(list)
        for mr in self.merge_requests:
            result[mr.project_name].append(mr)
        return dict(result)


def print_summary(summary: DailySummary, console: Console | None = None) -> None:
    """Print a formatted summary to the console.

    Args:
        summary: The daily summary to print
        console: Rich console (creates one if not provided)
    """
    if console is None:
        console = Console()

    date_str = summary.date.strftime("%Y-%m-%d")
    console.print()
    console.print(
        Panel.fit(
            f"[bold blue]GitLab Activity Summary[/bold blue]\n[dim]{date_str}[/dim]",
            border_style="blue",
        )
    )
    console.print()

    # Overview stats
    stats_table = Table(show_header=False, box=None)
    stats_table.add_column("Metric", style="cyan")
    stats_table.add_column("Value", style="green")
    stats_table.add_row("Total Commits", str(summary.total_commits))
    stats_table.add_row(
        "Merge Requests",
        f"{summary.total_merge_requests} ({summary.merged_count} merged, {summary.opened_count} opened)",
    )
    stats_table.add_row("New Projects", str(len(summary.new_projects)))
    console.print(stats_table)
    console.print()

    # New Projects
    if summary.new_projects:
        console.print("[bold yellow]New Projects[/bold yellow]")
        projects_table = Table(show_header=True, header_style="bold")
        projects_table.add_column("Project")
        projects_table.add_column("Description")

        for project in summary.new_projects:
            desc = project.description[:50] + "..." if project.description and len(project.description) > 50 else (project.description or "-")
            projects_table.add_row(project.path_with_namespace, desc)

        console.print(projects_table)
        console.print()

    # Commits by project
    if summary.commits:
        console.print("[bold yellow]Commits by Project[/bold yellow]")
        for project_name, commits in summary.commits_by_project.items():
            console.print(f"\n[cyan]{project_name}[/cyan] ({len(commits)} commits)")
            for commit in commits[:5]:  # Show first 5 commits
                console.print(f"  [dim]{commit.sha}[/dim] {commit.title} [dim]({commit.author})[/dim]")
            if len(commits) > 5:
                console.print(f"  [dim]... and {len(commits) - 5} more[/dim]")
        console.print()

    # Merge Requests by project
    if summary.merge_requests:
        console.print("[bold yellow]Merge Requests by Project[/bold yellow]")
        for project_name, mrs in summary.merge_requests_by_project.items():
            console.print(f"\n[cyan]{project_name}[/cyan] ({len(mrs)} MRs)")
            for mr in mrs:
                state_color = "green" if mr.state == "merged" else "yellow"
                console.print(
                    f"  [dim]!{mr.iid}[/dim] {mr.title} "
                    f"[{state_color}][{mr.state}][/{state_color}] "
                    f"[dim]({mr.author})[/dim]"
                )
        console.print()

    if not summary.commits and not summary.merge_requests and not summary.new_projects:
        console.print("[dim]No activity found for this period.[/dim]")
        console.print()


def generate_markdown(summary: DailySummary) -> str:
    """Generate a markdown report from the summary.

    Args:
        summary: The daily summary

    Returns:
        Markdown formatted string
    """
    date_str = summary.date.strftime("%Y-%m-%d")
    lines = [
        f"# GitLab Activity Summary - {date_str}",
        "",
        "## Overview",
        "",
        f"- **Total Commits**: {summary.total_commits}",
        f"- **Merge Requests**: {summary.total_merge_requests} ({summary.merged_count} merged, {summary.opened_count} opened)",
        f"- **New Projects**: {len(summary.new_projects)}",
        "",
    ]

    if summary.new_projects:
        lines.extend(["## New Projects", ""])
        for project in summary.new_projects:
            desc = f" - {project.description}" if project.description else ""
            lines.append(f"- [{project.path_with_namespace}]({project.web_url}){desc}")
        lines.append("")

    if summary.commits:
        lines.extend(["## Commits", ""])
        for project_name, commits in summary.commits_by_project.items():
            lines.append(f"### {project_name} ({len(commits)} commits)")
            lines.append("")
            for commit in commits:
                lines.append(f"- [`{commit.sha}`]({commit.web_url}) {commit.title} ({commit.author})")
            lines.append("")

    if summary.merge_requests:
        lines.extend(["## Merge Requests", ""])
        for project_name, mrs in summary.merge_requests_by_project.items():
            lines.append(f"### {project_name} ({len(mrs)} MRs)")
            lines.append("")
            for mr in mrs:
                state_badge = f"[{mr.state}]"
                lines.append(f"- [!{mr.iid}]({mr.web_url}) {mr.title} {state_badge} ({mr.author})")
            lines.append("")

    return "\n".join(lines)
