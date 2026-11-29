#!/bin/zsh
set -e
TASK_ROOT="${0:A:h}"
export PATH="/Applications/Docker.app/Contents/Resources/bin:$TASK_ROOT/.tools/node-v26.13.1-darwin-arm64/bin:$PATH"
cd "$TASK_ROOT/mvp"
docker compose up -d --wait db docling
cd "$TASK_ROOT/mvp/backend"
"$TASK_ROOT/mvp/.venv/bin/alembic" upgrade head
"$TASK_ROOT/mvp/.venv/bin/python" app/initial_data.py
exec "$TASK_ROOT/mvp/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8000
