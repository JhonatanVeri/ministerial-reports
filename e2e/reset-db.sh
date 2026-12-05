#!/usr/bin/env bash
# Recreate the e2e database and apply migrations (needs PostgreSQL with user app/app).
set -euo pipefail
export PGPASSWORD=app
psql -h localhost -U app -d postgres -q -c "drop database if exists app_e2e with (force)" -c "create database app_e2e"
cd "$(dirname "$0")/../backend"
DATABASE_URL=postgresql://app:app@localhost:5432/app_e2e .venv/bin/alembic upgrade head >/dev/null 2>&1
