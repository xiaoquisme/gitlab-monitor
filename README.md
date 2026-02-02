# GitLab Monitor

Generate daily summaries for GitLab projects, including merge requests and new repositories. Send reports to Slack with AI-powered MR summaries.

## Features

- Fetch merge requests and new projects from GitLab
- Group MRs by project
- AI-generated summaries for each MR (using OpenAI-compatible API)
- Send formatted reports to Slack
- Two-step workflow with caching for retry capability
- Docker support with scheduled daily runs

## Installation

```bash
uv sync
```

## Configuration

Create a `.env` file with your credentials:

```bash
# GitLab
GITLAB_URL=https://gitlab.example.com
GITLAB_TOKEN=glpat-xxxxxxxxxxxx

# Slack
SLACK_TOKEN=xoxb-xxxxxxxxxxxx
SLACK_CHANNEL=C0XXXXXXXXX

# AI (OpenAI-compatible API)
AI_BASE_URL=https://api.openai.com/v1
AI_API_KEY=sk-xxxxxxxxxxxx
AI_MODEL=gpt-4
```

### Token Setup

- **GitLab Token**: Settings > Access Tokens > create with `read_api` scope
- **Slack Token**: Create a Slack App, add `chat:write` scope, install to workspace
- **Slack Channel**: Right-click channel > View channel details > copy Channel ID

## Usage

### Manual Execution (Local)

```bash
# Generate summary for yesterday and send to Slack
uv run gitlab-monitor --slack

# Specific date
uv run gitlab-monitor --date 2024-01-15 --slack

# Export as markdown file
uv run gitlab-monitor --output report.md

# Two-step workflow (useful for retrying Slack failures)
uv run gitlab-monitor --cache           # Step 1: Fetch and cache data
uv run gitlab-monitor --from-cache --slack  # Step 2: Send to Slack
```

### Manual Execution (Docker)

```bash
# If container is running with docker-compose
docker compose exec gitlab-monitor gitlab-monitor --cache --slack

# Or run a one-off container
docker run --rm --env-file .env gitlab-monitor-gitlab-monitor gitlab-monitor --slack
```

### Scheduled Execution (Docker Cron)

The Docker cron setup runs automatically at **09:50 AM (Asia/Shanghai)** every day.

```bash
# Start the scheduled service
docker compose up -d

# Check status
docker compose ps

# View logs
docker compose logs -f

# Stop
docker compose down
```

## CLI Options

| Option | Description |
|--------|-------------|
| `--date YYYY-MM-DD` | Date to generate summary for (default: yesterday) |
| `--output FILE` | Export markdown report to file |
| `--project-id ID` | Only monitor specific project(s), can repeat |
| `--quiet` | Suppress console output |
| `--slack` | Send summary to Slack |
| `--cache` | Save fetched data to cache |
| `--from-cache` | Load from cache instead of fetching |

## Architecture

```
gitlab-monitor/
├── cli.py          # Command-line interface
├── client.py       # GitLab API client
├── fetchers.py     # Data fetchers (MRs, projects)
├── summary.py      # Data models and formatting
├── slack.py        # Slack integration
├── summarizer.py   # AI-powered MR summaries
└── cache.py        # JSON caching for two-step workflow
```

## Docker Files

| File | Purpose |
|------|---------|
| `Dockerfile` | Standard image for one-off runs |
| `Dockerfile.cron` | Image with cron for scheduled runs |
| `docker-compose.yml` | Easy deployment with cron |
| `entrypoint.sh` | Cron job setup script |
