#!/usr/bin/env bash
# WAL-safe SQLite backup, integrity verification, retention pruning, and optional off-host sync.
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/ai-event-planner}"
PYTHON_BIN="${PYTHON_BIN:-$APP_DIR/.venv/bin/python}"
BACKUP_DIR="${BACKUP_DIR:-$APP_DIR/data/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"

cd "$APP_DIR"
export PYTHONPATH="."

# 1. Create hot WAL-consistent backup + SHA-256 checksum
OUTPUT=$("$PYTHON_BIN" -m database.backup backup --label scheduled)
echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $OUTPUT"

# 2. Verify latest backup integrity & SHA-256 digest
LATEST_DB=$(ls -1t "$BACKUP_DIR"/*.db 2>/dev/null | head -n 1)
if [[ -z "${LATEST_DB:-}" ]]; then
  echo "ERROR: No backup database file found in $BACKUP_DIR" >&2
  exit 1
fi
"$PYTHON_BIN" -m database.backup verify "$LATEST_DB"

# 3. Prune backups older than retention window (default 30 days)
find "$BACKUP_DIR" -maxdepth 1 -type f \( -name "*.db" -o -name "*.db.sha256" \) -mtime +"$RETENTION_DAYS" -delete

# 4. Off-host encrypted replication (uncomment and configure target bucket/remote)
# aws s3 cp "$LATEST_DB" "s3://your-private-backups-bucket/ai-event-planner/" --sse AES256
# aws s3 cp "${LATEST_DB}.sha256" "s3://your-private-backups-bucket/ai-event-planner/" --sse AES256
# Or via rclone:
# rclone copy "$BACKUP_DIR" remote-encrypted:ai-event-planner-backups --include "*.db*"
