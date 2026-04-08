#!/bin/bash
# Script to inspect container data - use with: docker exec <container> /app/scripts/inspect_data.sh

set -e

echo "=== Container Data Inspection ==="
echo ""

echo "--- Docker Volume Info ---"
echo "Volume mount point: /app/data"
ls -la /app/data/ 2>/dev/null || echo "No /app/data directory found"
echo ""

echo "--- SQLite Database Files ---"
find /app/data -name "*.db" -o -name "*.sqlite" 2>/dev/null | while read db; do
    echo "Database: $db"
    echo "  Size: $(du -h "$db" 2>/dev/null | cut -f1)"
    echo "  Tables:"
    sqlite3 "$db" ".tables" 2>/dev/null | tr ' ' '\n' | while read table; do
        if [ -n "$table" ]; then
            count=$(sqlite3 "$db" "SELECT COUNT(*) FROM $table;" 2>/dev/null || echo "0")
            echo "    - $table ($count rows)"
        fi
    done
    echo ""
done

echo "--- Settings Table Contents ---"
if [ -f /app/data/system.db ]; then
    echo "All settings:"
    sqlite3 /app/data/system.db "SELECT key, length(value) as value_len FROM settings;" 2>/dev/null || echo "Could not read settings"
    echo ""
    echo "Credentials (if any):"
    sqlite3 /app/data/system.db "SELECT key, value FROM settings WHERE key LIKE '%credential%' OR key LIKE '%exchange%';" 2>/dev/null || echo "No credentials found"
fi
echo ""

echo "--- Audit Log (recent) ---"
if [ -f /app/data/system.db ]; then
    sqlite3 /app/data/system.db "SELECT action, timestamp FROM audit_log ORDER BY id DESC LIMIT 10;" 2>/dev/null || echo "No audit log"
fi
echo ""

echo "--- All Files in /app/data ---"
find /app/data -type f 2>/dev/null | head -20
echo ""

echo "--- Disk Usage ---"
df -h /app/data 2>/dev/null || echo "Could not get disk usage"
