# AILayer — Clean redo of the first end-to-end test

## What actually broke last time (two separate bugs, not one)

1. **The SQL mismatch you found.** With no live Postgres, `CatalogService.get_snapshot()`
   returned nothing, so the Planner had zero real schema to hand the LLM — it invented
   `iot.energy_consumption` with columns (`building_id`, `value`) that didn't exist anywhere,
   including in your own SQLite mock (which used `building_name`, `metric_value`). Patching
   the executor to hit SQLite doesn't fix this at the root — the LLM can still hallucinate a
   *different* schema on the next run, or against the real model.

2. **A real code bug I found while validating the fix**: `catalog/catalog_service.py` called
   `conn.executemany(...)` in `upsert_many()` and `replace_executor()`. In psycopg3,
   `executemany` only exists on a **cursor**, not the connection — so every catalog write was
   silently failing even when Postgres *was* reachable. That's why the catalog was empty even
   before you removed Postgres from the picture. Fixed in the attached patch (wraps the calls
   in `with conn.cursor() as cur:`).

The clean fix is to give the Planner a **real** schema to ground on, not to keep chasing
schema-name mismatches between an LLM guess and a hand-built mock table. Concretely: run a
real local PostgreSQL, seed one real table, let the existing (unmodified) catalog-refresh
flow introspect it. No changes to `text_to_sql_agent.py` are needed at all — I reverted your
SQLite monkey-patch back to the original file.

**I validated this whole path already**, end-to-end, in an isolated environment: real
Postgres, real Redis, the fixed `catalog_service.py`, the *unmodified* `text_to_sql_agent.py`,
running the actual FastAPI app through the actual LangGraph pipeline, with only the 5 LLM call
sites mocked (same technique your own `tests/` already use). Catalog introspection, SQL
execution against real data, executor review, aggregation, and synthesis all worked and
produced a real `final_response`. The only variable left for your run is whether the real
Capgemini-proxied model writes valid SQL now that it's given the actual schema — which it's
now trying to do with real information instead of guessing blind.

---

## 0. About the API key you pasted

You shared a live `OPENAI_API_KEY` (Capgemini proxy key) in plaintext in this chat. I haven't
used it or stored it anywhere. Since it's now in a chat transcript, it's worth rotating it if
your Capgemini proxy console lets you — cheap insurance.

---

## 1. Kill everything and start clean

In **every** terminal you had open for this project (JupyterLab terminals don't die when you
close the tab):

```bash
# Find anything still holding the app or its port
pkill -f "python main.py" 2>/dev/null
pkill -f "uvicorn" 2>/dev/null
lsof -i :8000 2>/dev/null   # if anything shows up, note the PID and: kill <PID>

# Confirm nothing is left
ps aux | grep -E "main.py|uvicorn" | grep -v grep
```

Leave two fresh terminals open: **Terminal 1** for the server, **Terminal 2** for the test
curl.

---

## 2. Check whether you can run Postgres in that container

You weren't sure whether `ceab5f8ec3c6` has what's needed. Run this once to check:

```bash
which psql pg_ctlcluster 2>&1
sudo -n true 2>&1 && echo "have passwordless sudo" || echo "no passwordless sudo (will prompt for password, or ask your GCP admin)"
service postgresql status 2>&1
```

- If `psql`/`pg_ctlcluster` exist and you have sudo → skip to step 3.
- If PostgreSQL isn't installed but you have sudo/apt:
  ```bash
  sudo apt-get update && sudo apt-get install -y postgresql
  ```
- If you have **no** sudo and no way to install or reach a Postgres server (not even a
  managed Cloud SQL instance you can point at) — tell me and we'll fall back to a properly
  *reversible* SQLite path instead (still an improvement over the ad-hoc patch, but the
  schema-hallucination risk isn't fully solved that way).

---

## 3. Start PostgreSQL and create the database

```bash
sudo service postgresql start
sudo -u postgres psql -c "ALTER USER postgres PASSWORD 'postgres';"
sudo -u postgres psql -c "CREATE DATABASE ailayer;"
```

(Use a real password / dedicated role instead of `postgres`/`postgres` if this box is anything
other than a throwaway test container.)

---

## 4. Apply the patch

Unzip `ailayer_redo_patch.zip` into your project root (`/home/jupyter/projects/ailayer/AILayer-main`),
overwriting the existing files:

```bash
cd /home/jupyter/projects/ailayer/AILayer-main
unzip -o /path/to/ailayer_redo_patch.zip -d .
```

This replaces/adds exactly four files:

- `catalog/catalog_service.py` — the `executemany` fix
- `agents/executors/text_to_sql/text_to_sql_agent.py` — **reverted to the original**
  (removes your SQLite monkey-patch; talks to real Postgres again)
- `scripts/seed_mock_postgres.py` — creates `building_iot.energy_consumption` and fills it
  with the same kind of synthetic data you generated before (4 buildings × 180 days × 24h),
  just in real Postgres instead of SQLite
- `tests/test_e2e_smoke.py` — a permanent regression test: boots the real FastAPI app against
  real Postgres/Redis with only the LLM calls mocked, so you can catch a wiring regression
  without burning API credits. Run it any time with `pytest tests/test_e2e_smoke.py -v`.

---

## 5. Seed the mock data

```bash
source .venv/bin/activate
export POSTGRES_URL="postgresql://postgres:postgres@localhost:5432/ailayer"
python scripts/seed_mock_postgres.py
```

Expect: `Seeded 17280 rows into building_iot.energy_consumption at ...`

---

## 6. Rewrite `.env`

Two changes from what you had: `POSTGRES_URL` now points at the real local Postgres, and
`POSTGRES_SCHEMAS` tells the catalog registrar which schema to introspect (`building_iot` —
matching the domain name the Gateway routes to, so the Planner's "prefer catalog entries whose
domain matches" rule lines up cleanly).

```
OPENAI_API_KEY=<your Capgemini proxy key>
OPENAI_API_BASE=https://openai.generative.engine.capgemini.com/v1
LLM_MODEL=anthropic.claude-haiku-4-5-20251001-v1:0
EMBEDDING_MODEL=text-embedding-3-large

CONFIDENCE_THRESHOLD=0.90
MAX_REPLAN_ATTEMPTS=3
MAX_REVIEWER_LLM_RETRIES=3
MAX_EXECUTOR_RETRIES=2

CATALOG_REFRESH_ON_STARTUP=true
POSTGRES_URL=postgresql://postgres:postgres@localhost:5432/ailayer
POSTGRES_SCHEMAS=building_iot
REDIS_URL=redis://localhost:6379

VECTOR_DB_URL=
COHERE_API_KEY=
DELTA_LAKE_PATH=
SPARK_MASTER=local[*]
MQTT_BROKER_URL=
TOOL_DEFINITIONS_PATH=
CAMERA_CONFIG_PATH=
SECURITY_ROLES_PATH=
```

(Blanked the `placeholder` values for the executors you're not testing yet — text_to_sql,
rag_retrieval, data_lake, vision, and api_tool all degrade gracefully when their config is
empty, they just log a skip notice instead of trying to connect to a literal string
`"placeholder"`.)

If Redis isn't running in that container either:

```bash
sudo service redis-server start
```
It's not strictly required — `ContextStore` catches Redis/Postgres errors and just logs a
warning — but running it removes the noise you saw last time (`Connection refused` /
`connection timeout`) and gives session history a working cache layer.

---

## 7. Start the server (Terminal 1)

Don't use `export $(cat .env | xargs)` — it silently mishandles empty values (like the blanked
ones above) and breaks on anything with spaces or `#` comments. Use:

```bash
cd /home/jupyter/projects/ailayer/AILayer-main
source .venv/bin/activate
set -a
source .env
set +a
python main.py
```

Watch for in the startup log:
- `Catalog startup complete.`
- No `CatalogService.get_snapshot failed` warning
- `Sessions table ensured.`

---

## 8. Run the test query (Terminal 2)

```bash
curl -s -X POST http://localhost:8000/run \
  -H "Content-Type: application/json" \
  -d '{"user_query": "Show me energy consumption for Building A this month"}' | python3 -m json.tool
```

Expect `status: "running"` (not `"failed"`) and a non-empty `final_response` with real numbers
pulled from the seeded data (Building A averages ~150 kWh baseline, higher 8am–6pm).

If it still fails, check Terminal 1's log for which stage failed — the log lines are already
labeled per-agent (`gateway`, `planner`, `text_to_sql[task_1]`, `review`, etc.), same shape as
your last run. Send me that log and I'll dig in.

---

## 9. Optional: confirm the plumbing without spending API credits

Before even touching the real LLM, you can prove the whole flow away from step 7/8 using the
mocked smoke test that's now part of the repo:

```bash
export POSTGRES_URL="postgresql://postgres:postgres@localhost:5432/ailayer"
export POSTGRES_SCHEMAS="building_iot"
export REDIS_URL="redis://localhost:6379"
export OPENAI_API_KEY="test-key"     # never called — LLM is mocked in this test
export CATALOG_REFRESH_ON_STARTUP=true
python -m pytest tests/test_e2e_smoke.py -v
python -m pytest -q     # full unit suite, should still be 40 passed
```

Both passed against this exact patch in my validation run before I handed it to you.
