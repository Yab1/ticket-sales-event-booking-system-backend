#!/bin/sh
set -e

# Collect static files, then start gunicorn. Migrations run before this script.

if [ -n "${DB_WAIT_SECONDS:-}" ]; then
    echo "Waiting for database... (${DB_WAIT_SECONDS}s)"
    sleep "${DB_WAIT_SECONDS}"
fi

if [ -z "${COLLECT_STATIC:-}" ] || [ "${COLLECT_STATIC}" != "0" ]; then
    echo "Collecting static files..."
    python manage.py collectstatic --noinput --clear
else
    echo "Skipping static files collection (COLLECT_STATIC=0)"
fi

echo "ticket-sales-event-booking-system-backend-entrypoint: ready-for-gunicorn"
echo "Starting Gunicorn+Uvicorn (ASGI) on port ${PORT:-8000}..."
exec gunicorn --config deploy/gunicorn.config.py config.asgi:application
