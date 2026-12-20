#!/usr/bin/env bash
# Restore CareerPilot from a backup made by scripts/backup.sh.
#
#   ./scripts/restore.sh backups/careerpilot-YYYYmmdd-HHMMSS.dump
#   ./scripts/restore.sh backups/careerpilot-YYYYmmdd-HHMMSS.dump.enc   (encrypted; asks for the passphrase
#                                                                      unless BACKUP_PASSPHRASE is set)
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
  echo "Usage: $0 backups/careerpilot-<timestamp>.dump[.enc]" >&2
  ls -1 backups/*.dump backups/*.dump.enc 2>/dev/null | tail -5 | sed 's/^/  available: /' >&2 || true
  exit 2
fi

# Read only the two settings we need from .env (never source it: values may contain shell characters).
env_value() { [ -f .env ] && grep -E "^$1=" .env | tail -1 | cut -d= -f2- | tr -d '"'"'"'\r' || true; }
DB_USER="$(env_value POSTGRES_USER)"; DB_USER="${DB_USER:-jobpilot}"
DB_NAME="$(env_value POSTGRES_DB)"; DB_NAME="${DB_NAME:-jobpilot}"

# Encrypted backups are decrypted into private temporary files that are always removed afterwards.
TMP_FILES=()
cleanup() { [ "${#TMP_FILES[@]}" -gt 0 ] && rm -f "${TMP_FILES[@]}"; return 0; }
trap cleanup EXIT
DECRYPTED=""
decrypt_to_tmp() {  # $1 encrypted file -> sets DECRYPTED to a private decrypted copy (no subshell, so cleanup sees it)
  DECRYPTED="$(mktemp "${TMPDIR:-/tmp}/careerpilot-restore.XXXXXX")"
  chmod 600 "$DECRYPTED"
  TMP_FILES+=("$DECRYPTED")
  if ! openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -pass env:BACKUP_PASSPHRASE -in "$1" -out "$DECRYPTED" 2>/dev/null; then
    echo "Couldn't decrypt $1 (wrong passphrase or damaged file). Nothing was changed." >&2
    exit 1
  fi
}
if [[ "$DUMP" == *.enc ]]; then
  command -v openssl >/dev/null || { echo "openssl is needed to restore an encrypted backup." >&2; exit 1; }
  if [ -z "${BACKUP_PASSPHRASE:-}" ]; then BACKUP_PASSPHRASE="$(env_value BACKUP_PASSPHRASE)"; fi
  if [ -z "${BACKUP_PASSPHRASE:-}" ]; then read -r -s -p "Backup passphrase: " BACKUP_PASSPHRASE; echo; fi
  export BACKUP_PASSPHRASE
  ENC_TAR="${DUMP%.dump.enc}.storage.tar.gz.enc"
  decrypt_to_tmp "$DUMP"; DUMP="$DECRYPTED"
  TAR=""
  if [ -f "$ENC_TAR" ]; then decrypt_to_tmp "$ENC_TAR"; TAR="$DECRYPTED"; fi
else
  TAR="${DUMP%.dump}.storage.tar.gz"
fi

if ! docker compose ps --status running --services 2>/dev/null | grep -qx db; then
  echo "The db container isn't running. Start it with: docker compose up -d db" >&2
  exit 1
fi

echo "Checking $DUMP ..."
docker compose exec -T db pg_restore --list < "$DUMP" > /dev/null

echo "Taking a safety backup of the current data first ..."
bash scripts/backup.sh

echo
echo "About to replace the contents of database '$DB_NAME' with $DUMP"
[ -n "$TAR" ] && [ -f "$TAR" ] && echo "and extract the storage archive into ./storage"
read -r -p "Type RESTORE to continue: " answer
if [ "$answer" != "RESTORE" ]; then
  echo "Cancelled. Nothing was changed."
  exit 1
fi

# Stop the API so nothing writes during the restore (the database container keeps running).
docker compose stop backend >/dev/null 2>&1 || true

docker compose exec -T db pg_restore -U "$DB_USER" -d "$DB_NAME" --clean --if-exists --no-owner --single-transaction < "$DUMP"
if [ -n "$TAR" ] && [ -f "$TAR" ]; then
  tar -xzf "$TAR"
fi

docker compose start backend >/dev/null
echo "Restore complete. The backend was restarted; it runs pending migrations on start if the backup is older."
