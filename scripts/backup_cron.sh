#!/bin/bash
# Cron-friendly backup - silent mode, suitable for crontab
# Add to crontab: 0 2 * * * /path/to/scripts/backup_cron.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="$PROJECT_DIR/backups"
TIMESTAMP=$(date +%Y%m%d)
LOGFILE="$PROJECT_DIR/logs/backup.log"

mkdir -p "$BACKUP_DIR" "$PROJECT_DIR/logs"

CONTAINER=$(docker-compose ps -q app 2>/dev/null | head -1)

if [ -z "$CONTAINER" ]; then
    echo "$(date): ERROR - Container not running" >> "$LOGFILE"
    exit 1
fi

# Keep only last 7 daily backups (adjust as needed)
find "$BACKUP_DIR" -name "system_*.db" -mtime +7 -delete 2>/dev/null || true

# Create backup
if docker cp "$CONTAINER:/app/data/system.db" "$BACKUP_DIR/system_$TIMESTAMP.db" 2>/dev/null; then
    echo "$(date): SUCCESS - Backup created: system_$TIMESTAMP.db" >> "$LOGFILE"
else
    echo "$(date): ERROR - Backup failed" >> "$LOGFILE"
    exit 1
fi
