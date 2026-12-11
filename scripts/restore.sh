#!/usr/bin/env bash
# Restore CareerPilot from a backup made by scripts/backup.sh.
#
#   ./scripts/restore.sh backups/careerpilot-YYYYmmdd-HHMMSS.dump
#
# This REPLACES the current database contents with the backup. Before touching anything it:
#   1. checks the dump is readable,
#   2. takes a fresh safety backup of the current state (scripts/backup.sh),
#   3. asks you to type RESTORE.
# The storage archive with the same timestamp (if present) is extracted over ./storage; existing files with the same
# name are replaced, other files are left alone.
set -euo pipefail
cd "$(dirname "$0")/.."

DUMP="${1:-}"
if [ -z "$DUMP" ] || [ ! -f "$DUMP" ]; then
  echo "Usage: $0 backups/careerpilot-<timestamp>.dump" >&2
  ls -1 backups/*.dump 2>/dev/null | tail -5 | sed 's/^/  available: /' >&2 || true
  exit 2
fi
TAR="${DUMP%.dump}.storage.tar.gz"

# Read only the two settings we need from .env (never source it: values may contain shell characters).
env_value() { [ -f .env ] && grep -E "^$1=" .env | tail -1 | cut -d= -f2- | tr -d '"'"'"'\r' || true; }
DB_USER="$(env_value POSTGRES_USER)"; DB_USER="${DB_USER:-jobpilot}"
DB_NAME="$(env_value POSTGRES_DB)"; DB_NAME="${DB_NAME:-jobpilot}"

if ! docker compose ps --status running --services 2>/dev/null | grep -qx db; then
  echo "The db container isn't running. Start it with: docker compose up -d db" >&2
  exit 1
fi

echo "Checking $DUMP ..."
docker compose exec -T db pg_restore --list < "$DUMP" > /dev/null

echo "Taking a safety backup of the current data first ..."
./scripts/backup.sh

echo
echo "About to replace the contents of database '$DB_NAME' with $DUMP"
[ -f "$TAR" ] && echo "and extract $TAR into ./storage"
read -r -p "Type RESTORE to continue: " answer
if [ "$answer" != "RESTORE" ]; then
  echo "Cancelled. Nothing was changed."
  exit 1
fi

# Stop the API so nothing writes during the restore (the database container keeps running).
docker compose stop backend >/dev/null 2>&1 || true

docker compose exec -T db pg_restore -U "$DB_USER" -d "$DB_NAME" --clean --if-exists --no-owner --single-transaction < "$DUMP"
if [ -f "$TAR" ]; then
  tar -xzf "$TAR"
fi

docker compose start backend >/dev/null
echo "Restore complete. The backend was restarted; it runs pending migrations on start if the backup is older."
