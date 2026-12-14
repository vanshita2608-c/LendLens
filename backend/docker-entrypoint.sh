#!/bin/sh
set -e

# Seed the database only if it has no data yet (e.g. a fresh Postgres volume).
python - <<'PY'
import subprocess, sys, os
from sqlalchemy import inspect, text
from app.db.session import engine

has_data = False
if inspect(engine).has_table("customers"):
    with engine.connect() as conn:
        has_data = conn.execute(text("SELECT 1 FROM customers LIMIT 1")).first() is not None

if not has_data:
    count = os.environ.get("SEED_COUNT", "10000")
    print(f"Database is empty: seeding {count} synthetic customers...", flush=True)
    subprocess.run([sys.executable, "-m", "data.generation.seed_data", "--count", count], check=True)
PY

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --app-dir backend
