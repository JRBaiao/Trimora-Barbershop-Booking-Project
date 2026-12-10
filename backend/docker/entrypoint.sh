#!/bin/sh
# Container entrypoint: prepare the database, then run the given command.
set -eu

python manage.py wait_for_db --timeout "${DB_WAIT_TIMEOUT:-60}"

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    python manage.py migrate --noinput
    # Rate limits and admin login lockouts are stored in a database cache table.
    python manage.py createcachetable
fi

if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
    # Idempotent: does nothing once the demo data exists.
    python manage.py seed_demo
fi

# Creates the first administrator from DJANGO_SUPERUSER_* if they are set.
# Never changes an existing account.
python manage.py ensure_superuser

exec "$@"
