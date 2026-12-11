#!/usr/bin/env bash
set -euo pipefail

# CineWave PostgreSQL Restore Script
# Usage: DATABASE_URL="postgresql://..." ./scripts/restore_postgres.sh ./backups/cinewave_20261211T000000Z.dump

: "${DATABASE_URL:?DATABASE_URL must be set}"
DUMP_FILE="${1:?Provide path to .dump file}"

if [ ! -f "$DUMP_FILE" ]; then
  echo "ERROR: Dump file not found: $DUMP_FILE" >&2
  exit 1
fi

PG_URI="${DATABASE_URL/postgresql+psycopg:\/\//postgresql:\/\/}"
echo "[$(date -u +%FT%TZ)] Restoring ${DUMP_FILE} into target PostgreSQL database..."
pg_restore --dbname="$PG_URI" --clean --if-exists --no-owner --no-acl "$DUMP_FILE"
echo "[$(date -u +%FT%TZ)] Restore finished."
