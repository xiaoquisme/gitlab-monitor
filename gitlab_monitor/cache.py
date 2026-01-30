"""Cache management for GitLab Monitor."""

import json
from datetime import datetime, timezone
from pathlib import Path

from .fetchers import CommitInfo, MergeRequestInfo, ProjectInfo
from .summary import DailySummary

DEFAULT_CACHE_DIR = Path.home() / ".cache" / "gitlab-monitor"


def get_cache_path(date: datetime, cache_dir: Path | None = None) -> Path:
    """Get cache file path for a specific date."""
    if cache_dir is None:
        cache_dir = DEFAULT_CACHE_DIR
    cache_dir.mkdir(parents=True, exist_ok=True)
    date_str = date.strftime("%Y-%m-%d")
    return cache_dir / f"summary-{date_str}.json"


def save_to_cache(summary: DailySummary, cache_dir: Path | None = None) -> Path:
    """Save summary to cache file.

    Args:
        summary: The summary to cache
        cache_dir: Optional cache directory

    Returns:
        Path to the cache file
    """
    cache_path = get_cache_path(summary.date, cache_dir)

    data = {
        "date": summary.date.isoformat(),
        "commits": [
            {
                "project_name": c.project_name,
                "sha": c.sha,
                "title": c.title,
                "author": c.author,
                "created_at": c.created_at.isoformat(),
                "web_url": c.web_url,
            }
            for c in summary.commits
        ],
        "merge_requests": [
            {
                "project_name": mr.project_name,
                "iid": mr.iid,
                "title": mr.title,
                "author": mr.author,
                "state": mr.state,
                "created_at": mr.created_at.isoformat(),
                "merged_at": mr.merged_at.isoformat() if mr.merged_at else None,
                "web_url": mr.web_url,
                "description": mr.description,
                "files_changed": mr.files_changed,
                "additions": mr.additions,
                "deletions": mr.deletions,
                "changed_files": mr.changed_files,
            }
            for mr in summary.merge_requests
        ],
        "new_projects": [
            {
                "name": p.name,
                "path_with_namespace": p.path_with_namespace,
                "description": p.description,
                "created_at": p.created_at.isoformat(),
                "web_url": p.web_url,
            }
            for p in summary.new_projects
        ],
    }

    cache_path.write_text(json.dumps(data, indent=2))
    return cache_path


def load_from_cache(date: datetime, cache_dir: Path | None = None) -> DailySummary:
    """Load summary from cache file.

    Args:
        date: Date to load
        cache_dir: Optional cache directory

    Returns:
        Cached summary

    Raises:
        FileNotFoundError: If cache file doesn't exist
    """
    cache_path = get_cache_path(date, cache_dir)

    if not cache_path.exists():
        raise FileNotFoundError(f"No cache found for {date.strftime('%Y-%m-%d')}")

    data = json.loads(cache_path.read_text())

    commits = [
        CommitInfo(
            project_name=c["project_name"],
            sha=c["sha"],
            title=c["title"],
            author=c["author"],
            created_at=datetime.fromisoformat(c["created_at"]),
            web_url=c["web_url"],
        )
        for c in data["commits"]
    ]

    merge_requests = [
        MergeRequestInfo(
            project_name=mr["project_name"],
            iid=mr["iid"],
            title=mr["title"],
            author=mr["author"],
            state=mr["state"],
            created_at=datetime.fromisoformat(mr["created_at"]),
            merged_at=datetime.fromisoformat(mr["merged_at"]) if mr["merged_at"] else None,
            web_url=mr["web_url"],
            description=mr.get("description"),
            files_changed=mr.get("files_changed", 0),
            additions=mr.get("additions", 0),
            deletions=mr.get("deletions", 0),
            changed_files=mr.get("changed_files"),
        )
        for mr in data["merge_requests"]
    ]

    new_projects = [
        ProjectInfo(
            name=p["name"],
            path_with_namespace=p["path_with_namespace"],
            description=p["description"],
            created_at=datetime.fromisoformat(p["created_at"]),
            web_url=p["web_url"],
        )
        for p in data["new_projects"]
    ]

    return DailySummary(
        date=datetime.fromisoformat(data["date"]),
        commits=commits,
        merge_requests=merge_requests,
        new_projects=new_projects,
    )
