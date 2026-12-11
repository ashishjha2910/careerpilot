#!/usr/bin/env bash
# Back up CareerPilot: a PostgreSQL dump plus the storage folder (exported resumes).
# Read-only for the app: it never stops containers or changes data.
#
#   ./scripts/backup.sh               -> backups/careerpilot-YYYYmmdd-HHMMSS.{dump,storage.tar.gz}
#
# Backups contain your personal data (and encrypted Gmail tokens). Keep them private; backups/ is git-ignored.
set -euo pipefail
cd "$(dirname "$0")/.."

# Read only the two settings we need from .env (never source it: values may contain shell characters).
env_value() { [ -f .env ] && grep -E "^$1=" .env | tail -1 | cut -d= -f2- | tr -d '"'"'"'\r' || true; }
DB_USER="$(env_value POSTGRES_USER)"; DB_USER="${DB_USER:-jobpilot}"
DB_NAME="$(env_value POSTGRES_DB)"; DB_NAME="${DB_NAME:-jobpilot}"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="backups"
mkdir -p "$OUT"
chmod 700 "$OUT" 2>/dev/null || true

if ! docker compose ps --status running --services 2>/dev/null | grep -qx db; then
  echo "The db container isn't running. Start it with: docker compose up -d db" >&2
  exit 1
fi

DUMP="$OUT/careerpilot-$STAMP.dump"
echo "Dumping database '$DB_NAME' ..."
docker compose exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" --format=custom --no-owner > "$DUMP.partial"
mv "$DUMP.partial" "$DUMP"

TAR="$OUT/careerpilot-$STAMP.storage.tar.gz"
if [ -d storage ]; then
  tar -czf "$TAR" storage
else
  tar -czf "$TAR" --files-from /dev/null
fi
chmod 600 "$DUMP" "$TAR" 2>/dev/null || true

# A dump that pg_restore can't list is not a backup.
docker compose exec -T db pg_restore --list < "$DUMP" > /dev/null
echo "Backup complete:"
ls -lh "$DUMP" "$TAR"
echo "Note: TOKEN_ENCRYPTION_KEY in .env is needed to use the Gmail tokens inside this backup. Keep a copy of .env somewhere safe too."
