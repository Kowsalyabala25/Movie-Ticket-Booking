#!/usr/bin/env bash
set -euo pipefail

# CineWave PostgreSQL Production Backup Script
# Usage: DATABASE_URL="postgresql://..." ./scripts/backup_postgres.sh

: "${DATABASE_URL:?DATABASE_URL must be set (postgresql://...)}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"

# Convert SQLAlchemy psycopg prefix if present (postgresql+psycopg:// -> postgresql://)
PG_URI="${DATABASE_URL/postgresql+psycopg:\/\//postgresql:\/\/}"

mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/cinewave_${STAMP}.dump"

echo "[$(date -u +%FT%TZ)] Starting PostgreSQL backup -> ${OUT_FILE}"
pg_dump --dbname="$PG_URI" --format=custom --no-owner --no-acl --file="$OUT_FILE"

if [ ! -s "$OUT_FILE" ]; then
  echo "ERROR: Backup file is empty!" >&2
  exit 1
fi

if [ -n "${BACKUP_S3_URI:-}" ]; then
  echo "[$(date -u +%FT%TZ)] Uploading backup to ${BACKUP_S3_URI}"
  aws s3 cp "$OUT_FILE" "${BACKUP_S3_URI%/}/cinewave_${STAMP}.dump"
fi

echo "[$(date -u +%FT%TZ)] Pruning local backups older than ${RETENTION_DAYS} days"
find "$BACKUP_DIR" -name "cinewave_*.dump" -type f -mtime +"$RETENTION_DAYS" -delete

echo "[$(date -u +%FT%TZ)] Backup completed successfully: ${OUT_FILE}"
