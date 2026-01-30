"""Send summaries to Slack."""

import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen

from .summarizer import get_ai_client, summarize_mr
from .summary import DailySummary


def get_slack_config() -> tuple[str, str | None]:
    """Get Slack configuration from environment."""
    token = os.environ.get("SLACK_TOKEN")
    channel = os.environ.get("SLACK_CHANNEL")

    if token:
        if not channel:
            raise ValueError(
                "SLACK_CHANNEL environment variable is required when using SLACK_TOKEN."
            )
        return token, channel

    webhook_url = os.environ.get("SLACK_WEBHOOK_URL")
    if webhook_url:
        return webhook_url, None

    raise ValueError(
        "Either SLACK_TOKEN or SLACK_WEBHOOK_URL environment variable is required."
    )


def format_slack_message(
    summary: DailySummary,
    mr_summaries: dict[str, str] | None = None,
) -> list[dict]:
    """Format summary as Slack message blocks (may return multiple messages).

    Args:
        summary: Daily summary to format
        mr_summaries: Dict mapping "project:iid" to AI-generated summary

    Returns:
        List of Slack message payloads (split if too long)
    """
    date_str = summary.date.strftime("%Y-%m-%d")
    mr_summaries = mr_summaries or {}

    all_blocks = []

    # Header
    all_blocks.append({
        "type": "header",
        "text": {"type": "plain_text", "text": f"📊 GitLab Activity Summary - {date_str}"},
    })

    # Overview stats
    all_blocks.append({
        "type": "section",
        "fields": [
            {"type": "mrkdwn", "text": f"*Commits:*\n{summary.total_commits}"},
            {"type": "mrkdwn", "text": f"*Merge Requests:*\n{summary.total_merge_requests} ({summary.merged_count} merged)"},
            {"type": "mrkdwn", "text": f"*New Projects:*\n{len(summary.new_projects)}"},
        ],
    })
    all_blocks.append({"type": "divider"})

    # New projects (all)
    if summary.new_projects:
        all_blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*🆕 New Projects*"},
        })
        for project in summary.new_projects:
            desc = f" - {project.description[:80]}..." if project.description and len(project.description) > 80 else (f" - {project.description}" if project.description else "")
            all_blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"• <{project.web_url}|{project.path_with_namespace}>{desc}"},
            })
        all_blocks.append({"type": "divider"})

    # MRs grouped by project
    if summary.merge_requests:
        all_blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*🔀 Merge Requests by Project*"},
        })

        mrs_by_project = summary.merge_requests_by_project
        for project_name, mrs in sorted(mrs_by_project.items()):
            # Project header
            merged = sum(1 for mr in mrs if mr.state == "merged")
            opened = sum(1 for mr in mrs if mr.state == "opened")
            status = f"({merged} merged, {opened} opened)" if merged and opened else f"({merged} merged)" if merged else f"({opened} opened)"

            all_blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*{project_name}* {status}"},
            })

            # Each MR
            for mr in mrs:
                state_emoji = "✅" if mr.state == "merged" else "🟡"
                key = f"{mr.project_name}:{mr.iid}"
                ai_summary = mr_summaries.get(key, mr.title)

                # Build MR line with details
                mr_text = f"{state_emoji} <{mr.web_url}|!{mr.iid}> *{ai_summary}*"
                if mr.files_changed:
                    mr_text += f" ({mr.files_changed} files)"
                mr_text += f" _by {mr.author}_"

                all_blocks.append({
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": mr_text},
                })

        all_blocks.append({"type": "divider"})

    # Commits grouped by project (only show if no MRs)
    if summary.commits and not summary.merge_requests:
        all_blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*📝 Commits by Project*"},
        })

        commits_by_project = summary.commits_by_project
        for project_name, commits in sorted(commits_by_project.items()):
            # Project header with commit count
            all_blocks.append({
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*{project_name}* ({len(commits)} commits)"},
            })

            # Each commit
            commit_lines = []
            for commit in commits:
                commit_lines.append(f"• `{commit.sha}` {commit.title} _({commit.author})_")

            # Join commits in batches to avoid block size limits
            batch_size = 10
            for i in range(0, len(commit_lines), batch_size):
                batch = commit_lines[i:i + batch_size]
                all_blocks.append({
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": "\n".join(batch)},
                })

    # Footer
    all_blocks.append({
        "type": "context",
        "elements": [{"type": "mrkdwn", "text": f"Generated by gitlab-monitor • {date_str}"}],
    })

    # Split into multiple messages if needed (Slack limit: 50 blocks per message)
    messages = []
    max_blocks = 45  # Leave some margin

    for i in range(0, len(all_blocks), max_blocks):
        chunk = all_blocks[i:i + max_blocks]
        messages.append({"blocks": chunk})

    return messages


def send_to_slack(
    summary: DailySummary,
    token: str | None = None,
    channel: str | None = None,
    use_ai: bool = True,
) -> None:
    """Send summary to Slack with AI-generated MR summaries.

    Args:
        summary: Daily summary to send
        token: Slack token or webhook URL
        channel: Slack channel
        use_ai: Whether to use AI for MR summaries
    """
    if token is None:
        token, channel = get_slack_config()

    # Generate AI summaries if enabled
    mr_summaries = {}
    if use_ai:
        client = get_ai_client()
        if client:
            for mr in summary.merge_requests:
                key = f"{mr.project_name}:{mr.iid}"
                mr_summaries[key] = summarize_mr(mr, client)

    messages = format_slack_message(summary, mr_summaries)

    # Send all messages
    for message in messages:
        if token.startswith("xox"):
            _send_with_token(token, channel, message)
        else:
            _send_with_webhook(token, message)


def _send_with_token(token: str, channel: str, message: dict) -> None:
    """Send message using Slack API with token."""
    url = "https://slack.com/api/chat.postMessage"

    payload = {"channel": channel, **message}
    data = json.dumps(payload).encode("utf-8")

    request = Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
            if not result.get("ok"):
                error = result.get("error", "Unknown error")
                raise URLError(f"Slack API error: {error}")
    except URLError as e:
        raise URLError(f"Failed to send to Slack: {e}") from e


def _send_with_webhook(webhook_url: str, message: dict) -> None:
    """Send message using Slack webhook."""
    data = json.dumps(message).encode("utf-8")
    request = Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=30) as response:
            if response.status != 200:
                raise URLError(f"Slack returned status {response.status}")
    except URLError as e:
        raise URLError(f"Failed to send to Slack: {e}") from e
