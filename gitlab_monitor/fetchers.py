"""Fetch activities from GitLab API."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import gitlab


@dataclass
class CommitInfo:
    """Information about a commit."""

    project_name: str
    sha: str
    title: str
    author: str
    created_at: datetime
    web_url: str


@dataclass
class MergeRequestInfo:
    """Information about a merge request."""

    project_name: str
    iid: int
    title: str
    author: str
    state: str
    created_at: datetime
    merged_at: datetime | None
    web_url: str
    description: str | None = None
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    changed_files: list[str] | None = None


@dataclass
class ProjectInfo:
    """Information about a project."""

    name: str
    path_with_namespace: str
    description: str | None
    created_at: datetime
    web_url: str


def get_yesterday_range() -> tuple[datetime, datetime]:
    """Get the start and end of yesterday in UTC."""
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday_start = today_start - timedelta(days=1)
    yesterday_end = today_start - timedelta(seconds=1)
    return yesterday_start, yesterday_end


def parse_datetime(dt_str: str) -> datetime:
    """Parse GitLab datetime string to datetime object."""
    # GitLab returns ISO format with Z or +00:00
    if dt_str.endswith("Z"):
        dt_str = dt_str[:-1] + "+00:00"
    return datetime.fromisoformat(dt_str)


def fetch_commits(
    gl: gitlab.Gitlab,
    project_ids: list[int] | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> list[CommitInfo]:
    """Fetch commits from projects.

    Args:
        gl: GitLab client
        project_ids: List of project IDs to fetch from. If None, fetch from all accessible.
        since: Start datetime (default: yesterday start)
        until: End datetime (default: yesterday end)

    Returns:
        List of commit information
    """
    if since is None or until is None:
        since, until = get_yesterday_range()

    commits = []
    projects = _get_projects(gl, project_ids)

    for project in projects:
        try:
            project_commits = project.commits.list(
                since=since.isoformat(),
                until=until.isoformat(),
                all=True,
            )
            for commit in project_commits:
                commits.append(
                    CommitInfo(
                        project_name=project.path_with_namespace,
                        sha=commit.short_id,
                        title=commit.title,
                        author=commit.author_name,
                        created_at=parse_datetime(commit.created_at),
                        web_url=commit.web_url,
                    )
                )
        except gitlab.exceptions.GitlabError:
            # Skip projects we can't access
            continue

    return commits


def fetch_merge_requests(
    gl: gitlab.Gitlab,
    project_ids: list[int] | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    include_changes: bool = True,
) -> list[MergeRequestInfo]:
    """Fetch merge requests from projects.

    Args:
        gl: GitLab client
        project_ids: List of project IDs to fetch from. If None, fetch from all accessible.
        since: Start datetime (default: yesterday start)
        until: End datetime (default: yesterday end)
        include_changes: Whether to fetch MR change details (slower but more info)

    Returns:
        List of merge request information
    """
    if since is None or until is None:
        since, until = get_yesterday_range()

    merge_requests = []
    projects = _get_projects(gl, project_ids)

    for project in projects:
        try:
            # Get MRs created or updated in the time range
            mrs = project.mergerequests.list(
                updated_after=since.isoformat(),
                updated_before=until.isoformat(),
                all=True,
            )
            for mr in mrs:
                created_at = parse_datetime(mr.created_at)
                merged_at = parse_datetime(mr.merged_at) if mr.merged_at else None

                # Only include if created or merged yesterday
                is_created_yesterday = since <= created_at <= until
                is_merged_yesterday = merged_at and since <= merged_at <= until

                if is_created_yesterday or is_merged_yesterday:
                    # Fetch change details if requested
                    files_changed = 0
                    additions = 0
                    deletions = 0
                    changed_files = []

                    if include_changes:
                        try:
                            changes = mr.changes()
                            if "changes" in changes:
                                for change in changes["changes"]:
                                    files_changed += 1
                                    changed_files.append(change.get("new_path", change.get("old_path", "")))
                            # Get diff stats if available
                            if hasattr(mr, "diff_refs"):
                                diff_stats = getattr(mr, "changes_count", None)
                                if diff_stats:
                                    files_changed = int(diff_stats)
                        except gitlab.exceptions.GitlabError:
                            pass

                    merge_requests.append(
                        MergeRequestInfo(
                            project_name=project.path_with_namespace,
                            iid=mr.iid,
                            title=mr.title,
                            author=mr.author["username"],
                            state=mr.state,
                            created_at=created_at,
                            merged_at=merged_at,
                            web_url=mr.web_url,
                            description=mr.description,
                            files_changed=files_changed,
                            additions=additions,
                            deletions=deletions,
                            changed_files=changed_files if changed_files else None,
                        )
                    )
        except gitlab.exceptions.GitlabError:
            continue

    return merge_requests


def fetch_new_projects(
    gl: gitlab.Gitlab,
    since: datetime | None = None,
    until: datetime | None = None,
) -> list[ProjectInfo]:
    """Fetch newly created projects.

    Args:
        gl: GitLab client
        since: Start datetime (default: yesterday start)
        until: End datetime (default: yesterday end)

    Returns:
        List of new project information
    """
    if since is None or until is None:
        since, until = get_yesterday_range()

    new_projects = []

    # Get projects created in the time range
    projects = gl.projects.list(
        order_by="created_at",
        sort="desc",
        all=True,
        membership=True,
    )

    for project in projects:
        created_at = parse_datetime(project.created_at)
        if since <= created_at <= until:
            new_projects.append(
                ProjectInfo(
                    name=project.name,
                    path_with_namespace=project.path_with_namespace,
                    description=project.description,
                    created_at=created_at,
                    web_url=project.web_url,
                )
            )
        elif created_at < since:
            # Projects are sorted by created_at desc, so we can stop early
            break

    return new_projects


def _get_projects(gl: gitlab.Gitlab, project_ids: list[int] | None = None):
    """Get projects to process.

    Args:
        gl: GitLab client
        project_ids: Specific project IDs, or None for all accessible

    Returns:
        Iterator of projects
    """
    if project_ids:
        for pid in project_ids:
            try:
                yield gl.projects.get(pid)
            except gitlab.exceptions.GitlabError:
                continue
    else:
        # Get all projects user has access to
        yield from gl.projects.list(membership=True, iterator=True)
