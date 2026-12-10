#!/usr/bin/env bash
# Back up the Trimora database and uploaded images from the running stack.
#
#   scripts/backup.sh [backup-dir]          default directory: ./backups
#
# Environment:
#   COMPOSE_FILE            compose file of the stack (default docker-compose.prod.yml)
#   BACKUP_RETENTION_DAYS   delete backups older than this (default 14)
#
# Backups contain customer data: keep them private and store a copy off-site.
# Example cron entry (daily at 03:15):
#   15 3 * * * cd /srv/trimora && scripts/backup.sh >> backups/backup.log 2>&1
set -euo pipefail

cd "$(dirname "$0")/.."
compose_file="${COMPOSE_FILE:-docker-compose.prod.yml}"
dest="${1:-backups}"
keep_days="${BACKUP_RETENTION_DAYS:-14}"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"

compose() { docker compose -f "$compose_file" "$@"; }

umask 077
mkdir -p "$dest"
trap 'rm -f "$dest"/*.partial' EXIT

db_file="$dest/trimora-db-$stamp.dump"
compose exec -T db sh -c 'pg_dump --format=custom --no-owner --username="$POSTGRES_USER" "$POSTGRES_DB"' \
    > "$db_file.partial"
mv "$db_file.partial" "$db_file"

media_file="$dest/trimora-media-$stamp.tar.gz"
compose exec -T backend tar -C /data -czf - media > "$media_file.partial"
mv "$media_file.partial" "$media_file"

find "$dest" -maxdepth 1 -type f -name 'trimora-*' -mtime "+$keep_days" -delete

echo "$(date -u +%FT%TZ) backup written: $db_file ($(du -h "$db_file" | cut -f1)), $media_file"
