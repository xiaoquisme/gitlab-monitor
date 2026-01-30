# GitLab Monitor

Generate daily summaries for GitLab projects, including commits, merge requests, and new repositories.

## Installation

```bash
uv sync
```

## Configuration

Set environment variables:

```bash
export GITLAB_URL="https://gitlab.com"  # or your GitLab instance
export GITLAB_TOKEN="your-personal-access-token"
```

Create a token at **Settings > Access Tokens** with `read_api` scope.

## Usage

```bash
# Summary for yesterday
uv run gitlab-monitor

# Specific date
uv run gitlab-monitor --date 2024-01-15

# Export as markdown
uv run gitlab-monitor --output report.md

# Specific projects
uv run gitlab-monitor --project-id 123 --project-id 456
```

## Docker

```bash
docker build -t gitlab-monitor .

docker run --rm \
  -e GITLAB_URL="https://gitlab.com" \
  -e GITLAB_TOKEN="your-token" \
  gitlab-monitor
```
