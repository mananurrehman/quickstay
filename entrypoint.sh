#!/bin/sh
set -eu
export FLASK_ENV=production
export FLASK_DEBUG=0
# Compose waits for database health. A bad configuration must fail startup.
flask --app run db upgrade
exec gunicorn --bind 0.0.0.0:5000 --workers 2 --timeout 45 --error-logfile - run:app
