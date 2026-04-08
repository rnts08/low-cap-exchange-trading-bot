#!/bin/bash
# Backup script - run from host machine
# Usage: ./scripts/backup.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="$PROJECT_DIR/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

mkdir -p "$BACKUP_DIR"

echo "=== Trade Bot Backup ==="
echo "Timestamp: $(date)"
echo "Backup directory: $BACKUP_DIR"

# Get container name or ID
CONTAINER=$(docker-compose ps -q app 2>/dev/null | head -1)

if [ -z "$CONTAINER" ]; then
    echo "ERROR: Container not running. Start with: docker-compose up -d"
    exit 1
fi

# Copy database from container
echo "Copying database from container..."
docker cp "$CONTAINER:/app/data/system.db" "$BACKUP_DIR/system_$TIMESTAMP.db"

# Also backup any other data files
echo "Copying other data files..."
docker cp "$CONTAINER:/app/data/." "$BACKUP_DIR/data_$TIMESTAMP/" 2>/dev/null || true

# List backups
echo ""
echo "Backup complete! Files in $BACKUP_DIR:"
ls -lah "$BACKUP_DIR"/system_*.db 2>/dev/null | tail -5

echo ""
echo "To restore a backup:"
echo "  docker cp $BACKUP_DIR/system_YYYYMMDD_HHMMSS.db <container>:/app/data/system.db"
echo "  docker restart \$(docker-compose ps -q app)"
