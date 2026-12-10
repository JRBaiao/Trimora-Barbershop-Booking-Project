#!/usr/bin/env bash
# Restore a backup made by scripts/backup.sh. REPLACES the current data.
#
#   scripts/restore.sh backups/trimora-db-<stamp>.dump [backups/trimora-media-<stamp>.tar.gz]
#
# Environment:
#   COMPOSE_FILE   compose file of the stack (default docker-compose.prod.yml)
set -euo pipefail

cd "$(dirname "$0")/.."
compose_file="${COMPOSE_FILE:-docker-compose.prod.yml}"
db_dump="${1:?Usage: scripts/restore.sh <db.dump> [media.tar.gz]}"
media_archive="${2:-}"

compose() { docker compose -f "$compose_file" "$@"; }

[ -f "$db_dump" ] || { echo "No such file: $db_dump" >&2; exit 1; }
[ -z "$media_archive" ] || [ -f "$media_archive" ] || { echo "No such file: $media_archive" >&2; exit 1; }

echo "This replaces ALL data of the stack in $compose_file with:"
echo "  database: $db_dump"
[ -n "$media_archive" ] && echo "  images:   $media_archive"
read -r -p "Type 'restore' to continue: " answer
[ "$answer" = "restore" ] || { echo "Cancelled."; exit 1; }

# No bookings may be written while the database is being replaced.
compose stop backend

compose exec -T db sh -c \
    'pg_restore --clean --if-exists --no-owner --single-transaction --username="$POSTGRES_USER" --dbname="$POSTGRES_DB"' \
    < "$db_dump"

if [ -n "$media_archive" ]; then
    compose run --rm -T --no-deps --entrypoint sh backend \
        -c 'find /data/media -mindepth 1 -delete && tar -C /data -xzf -' < "$media_archive"
fi

compose start backend
echo "Restore complete."
