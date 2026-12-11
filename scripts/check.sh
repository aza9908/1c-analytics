#!/usr/bin/env bash
# Run every check an agent or CI must pass before a commit.
#   bash scripts/check.sh
# Needs: node_modules (npm ci), .venv with requirements-dev.txt,
# .venv-etl with airflow/requirements.txt + pytest (see AGENTS.md).
set -euo pipefail
cd "$(dirname "$0")/.."

API_PY="${API_PY:-.venv/bin/python}"
ETL_PY="${ETL_PY:-.venv-etl/bin/python}"

echo "== frontend: eslint"
npx eslint
echo "== frontend: tsc"
npx tsc --noEmit
echo "== python: ruff"
"$API_PY" -m ruff check api etl mcp_server tests
echo "== shell: bash -n"
for f in scripts/*.sh; do bash -n "$f"; done
echo "== api tests"
"$API_PY" -m pytest -q tests/test_api_auth.py
echo "== etl tests"
"$ETL_PY" -m pytest -q tests/test_etl.py
echo "== all checks passed"
