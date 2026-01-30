#!/bin/bash
set -e

# Export environment variables for cron
printenv | grep -E '^(GITLAB_|SLACK_|AI_|TZ)' > /app/env.sh
sed -i 's/^/export /' /app/env.sh

# Create cron job - runs at 09:50 every day (local time, TZ=Asia/Shanghai)
echo "50 9 * * * root . /app/env.sh && /app/.venv/bin/gitlab-monitor --cache --slack >> /var/log/cron.log 2>&1" > /etc/cron.d/gitlab-monitor

# Set permissions
chmod 0644 /etc/cron.d/gitlab-monitor
crontab /etc/cron.d/gitlab-monitor

# Create log file
touch /var/log/cron.log

echo "GitLab Monitor scheduled for 09:50 AM (Asia/Shanghai)"
echo "Cron job installed. Waiting for scheduled time..."

# Start cron and tail logs
cron && tail -f /var/log/cron.log
