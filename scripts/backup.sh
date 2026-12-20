#!/usr/bin/env bash
# Back up CareerPilot: a PostgreSQL dump plus the storage folder (exported resumes).
# Read-only for the app: it never stops containers or changes data.
#
#   ./scripts/backup.sh               -> backups/careerpilot-YYYYmmdd-HHMMSS.{dump,storage.tar.gz}
#   ./scripts/backup.sh --encrypt     -> the same files encrypted, with a .enc suffix (asks for a passphrase)
#
# Encryption also turns on when BACKUP_PASSPHRASE is set (in the environment or .env). Files are encrypted with
# `openssl enc -aes-256-cbc -pbkdf2 -iter 600000`; the passphrase is passed to openssl through an environment
# variable, never on the command line. Without the passphrase an encrypted backup can't be restored.
#
# Backups contain your personal data (and encrypted Gmail tokens). Keep them private; backups/ is git-ignored.
set -euo pipefail
cd "$(dirname "$0")/.."

ENCRYPT=0
for arg in "$@"; do
  case "$arg" in
    --encrypt) ENCRYPT=1 ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

# Read only the two settings we need from .env (never source it: values may contain shell characters).
env_value() { [ -f .env ] && grep -E "^$1=" .env | tail -1 | cut -d= -f2- | tr -d '"'"'"'\r' || true; }
DB_USER="$(env_value POSTGRES_USER)"; DB_USER="${DB_USER:-jobpilot}"
DB_NAME="$(env_value POSTGRES_DB)"; DB_NAME="${DB_NAME:-jobpilot}"
if [ -z "${BACKUP_PASSPHRASE:-}" ]; then BACKUP_PASSPHRASE="$(env_value BACKUP_PASSPHRASE)"; fi
if [ -n "${BACKUP_PASSPHRASE:-}" ]; then ENCRYPT=1; fi
if [ "$ENCRYPT" = 1 ]; then
  command -v openssl >/dev/null || { echo "openssl is needed for encrypted backups." >&2; exit 1; }
  if [ -z "${BACKUP_PASSPHRASE:-}" ]; then
    read -r -s -p "Backup passphrase: " BACKUP_PASSPHRASE; echo
    read -r -s -p "Repeat passphrase: " again; echo
    [ "$BACKUP_PASSPHRASE" = "$again" ] || { echo "Passphrases don't match. Nothing was written." >&2; exit 1; }
  fi
  [ "${#BACKUP_PASSPHRASE}" -ge 12 ] || { echo "Use a passphrase of at least 12 characters." >&2; exit 1; }
  export BACKUP_PASSPHRASE
fi
encrypt_file() {  # $1 -> $1.enc, then remove the plain file
  openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt -pass env:BACKUP_PASSPHRASE -in "$1" -out "$1.enc.partial"
  mv "$1.enc.partial" "$1.enc"
  chmod 600 "$1.enc" 2>/dev/null || true
}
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

if [ "$ENCRYPT" = 1 ]; then
  encrypt_file "$DUMP"
  encrypt_file "$TAR"
  # Check the encrypted copy decrypts to a readable dump before the plain files go.
  openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -pass env:BACKUP_PASSPHRASE -in "$DUMP.enc" \
    | docker compose exec -T db pg_restore --list > /dev/null
  rm -f "$DUMP" "$TAR"
  DUMP="$DUMP.enc"; TAR="$TAR.enc"
fi
echo "Backup complete:"
ls -lh "$DUMP" "$TAR"
[ "$ENCRYPT" = 1 ] && echo "Encrypted. Keep the passphrase safe: without it this backup can't be restored."
echo "Note: TOKEN_ENCRYPTION_KEY in .env is needed to use the Gmail tokens inside this backup. Keep a copy of .env somewhere safe too."
