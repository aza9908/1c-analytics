<!-- BEGIN:nextjs-agent-rules -->
# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` before writing any code. Heed deprecation notices.
<!-- END:nextjs-agent-rules -->

# 1C Analytics

Sales, margin and stock analytics on top of 1C. Python loaders pull 1C OData
into Postgres (`raw` JSONB, then `mart` tables and materialized views), FastAPI
serves `mart` over HTTP, Next.js 16 renders the dashboards and proxies
`/api/*` to FastAPI. An MCP server gives LLM agents read-only access to `mart`.
Architecture notes: `ARCHITECTURE.md`; table map: `docs/mart-map.md`.

## Layout

- `etl/loaders/`: one module per entity (stores, products, analytics_keys,
  cost_balance, receipts, sales, inventory); `etl/onec/client.py` is the OData client
- `migrations/NNN_*.sql`: numbered SQL, applied by hand in order (no migration tool)
- `api/`: FastAPI, `routers/{health,live,data,etl}.py`; auth in `api/deps.py`
- `app/`, `components/`, `lib/`: Next.js; login and cookie auth in `lib/auth.ts` + `middleware.ts`
- `mcp_server/server.py`: MCP server (streamable HTTP)
- `infra/`: systemd units, cron, nginx; `scripts/run_loader.sh` is the cron runner
- `tests/`: pytest (`test_api_auth.py` needs the API venv, `test_etl.py` the ETL venv)

## Setup

```bash
npm ci
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt          # API + dev tools
python3 -m venv .venv-etl && .venv-etl/bin/pip install -r airflow/requirements.txt pytest   # ETL
```

Two venvs because `api/requirements.txt` and `airflow/requirements.txt` pin
different pydantic versions.

## Commands

```bash
npm run dev                         # dashboards on :3000 (needs API_URL in .env.local)
.venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8000
PYTHONPATH=. .venv-etl/bin/python -m etl.loaders.<entity>   # one loader (needs .env and 1C access)
npm run check                       # eslint, tsc, ruff, bash -n, pytest: run before every commit
npx next build                      # production build
```

## Rules for changes

- Every FastAPI router except `health` is mounted with `require_api_key`. Keep
  it that way for new routers; add the path to `tests/test_api_auth.py`.
- With `ONEC_ENV=production` the API refuses to start without `API_KEY`.
  In production Next.js refuses `admin`/default `AUTH_SECRET` (503 until set).
- Loaders must not leave `mart` half-written: download first, then write in one
  transaction (see `inventory.replace_inventory`). Writes are upserts by 1C keys.
- Schema changes go in a new `migrations/NNN_*.sql`; never edit an applied one.
- Keep pure logic (date windows, watermarks) in functions with tests.

## Do not

- Commit `.env` or `.env.local` (1C OData and DB credentials). Only `*.example` files are tracked.
- Run loaders, migrations or `scripts/*.sh` against the production database or 1C from an agent session.
- Expose FastAPI or the MCP server beyond localhost without `API_KEY` / `MCP_TOKEN`.
- Assume Docker in production: prod runs on systemd + cron under `/opt/1c_analytics`.
