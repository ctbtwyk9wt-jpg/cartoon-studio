#!/bin/sh
set -eu

# Apply schema migrations before serving traffic. SQLite creates parent dirs in alembic/env.py.
if [ -f /app/alembic.ini ]; then
  alembic upgrade head
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
