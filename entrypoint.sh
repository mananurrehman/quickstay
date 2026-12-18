#!/bin/bash
# entrypoint.sh
# Runs INSIDE container before Flask starts

set -e

echo "=========================================="
echo "🚀 QuickStay Container Starting..."
echo "=========================================="

# ========== WAIT FOR DATABASE ==========
echo "⏳ Waiting for database..."
while ! python -c "
try:
    from app import create_app
    from app.extensions import db
    app = create_app('production')
    with app.app_context():
        db.engine.connect()
        print('connected')
except Exception:
    exit(1)
" 2>/dev/null; do
    echo "⏳ Database not ready, retrying in 3 seconds..."
    sleep 3
done
echo "✅ Database connected!"

# Apply the versioned constraints before accepting requests.
flask --app run db upgrade || exit 1

echo "🌐 Starting Flask..."
echo "=========================================="
exec python run.py