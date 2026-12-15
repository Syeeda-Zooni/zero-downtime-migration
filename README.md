# Zero-Downtime Schema Migration & Time-Travel Rollback

A hands-on project to learn how to change a live PostgreSQL schema without taking the application down, and how to undo the change safely if something goes wrong.

**Status:** work in progress. Phases 0-9 are built (database, v1 app, load generator, expand migration, dual-write trigger, backfill, v2 app). Phase 10 onward (traffic switch, rollback, canary, monitoring) is still to do.

---

## The problem

Rolling back application code is easy: redeploy the old version and nothing is lost, because code is stateless.

Rolling back a database change is hard. The database holds live customer data, and the old version of the app may no longer work with the new structure. Two things go wrong when a schema is changed in one step:

1. **The app breaks.** If a column the running app still uses is renamed or dropped, every query that mentions it fails.
2. **The app freezes.** Some `ALTER TABLE` statements need an exclusive lock. While they wait for it, every other query on that table queues up behind them, even though the migration itself is fast.

## The approach: expand and contract

Never change the schema in one step.

1. **Expand:** add the new columns next to the old ones. Remove nothing.
2. **Migrate:** keep old and new columns in sync (database triggers), fill in the old rows in small batches (backfill), and run the new app version alongside the old one.
3. **Contract:** drop the old columns only after the new version is proven healthy. This step is deliberate and cannot be undone, so it happens last.

The example used here: v1 stores a person's name in one column, `full_name`. v2 stores `first_name` and `last_name`, and orders gain a `currency` column.

---

## What has been built

| Phase | What | Status |
|---|---|---|
| 0 | Project setup | Done |
| 1 | PostgreSQL 16 in Docker Compose, v1 schema (`users`, `orders`) | Done |
| 2 | Seed script: 50,000 users with deliberately messy names, 150,000 orders | Done |
| 3 | v1 API (FastAPI): create and read users and orders, health check | Done |
| 4 | Load generator that records every request and every confirmed order id | Done |
| 5 | Two unsafe migrations run under load, to measure the failure modes | Done |
| 6 | Expand migration: add `first_name`, `last_name`, `currency` | Done |
| 7 | Name-splitting function and dual-write trigger on `users` | Done |
| 8 | Throttled backfill of existing rows | Done |
| 9 | v2 API running next to v1 on the same database | Built and running; cross-version read/write checks still to be recorded |
| 10 | Full migration under load, traffic switch, manual rollback, zero-lost-orders check | To do |
| Later | Canary proxy, Prometheus alerts with automatic rollback, SQL linter in CI, dashboard, cloud deployment, comparison with pgroll | To do |

### How the dual-write trigger works

A `BEFORE INSERT OR UPDATE` trigger on `users` keeps the two representations of a name consistent:

- If a write supplies only `full_name` (v1 behaviour), the trigger fills in `first_name` and `last_name` using a splitter function.
- If a write supplies the parts (v2 behaviour), the trigger builds `full_name` from them.

Because it is a `BEFORE` trigger, it only edits the row being written, so it cannot trigger itself in a loop.

### Name splitting rules

- Trim the name and collapse repeated spaces.
- Split on the **last** space: `Mary Ann Smith` becomes `Mary Ann` and `Smith`.
- A single name (`Madonna`) gets an empty last name, not `NULL`. `NULL` is kept to mean "not filled in yet".

### The backfill and the `app.backfill` flag

The backfill fills `first_name` and `last_name` for old rows in batches of 500, committing after each batch and pausing briefly between batches. It uses `FOR UPDATE SKIP LOCKED` so it never waits on a row that v1 is updating.

A problem found by testing: when the backfill filled in the parts, the trigger saw "the parts changed" and rebuilt `full_name` from them, silently rewriting data that v1 owns. The fix is a per-transaction flag (`SET LOCAL app.backfill = 'on'`). When it is set, the trigger leaves `full_name` alone.

---

## Results so far

All runs were on a laptop, with Postgres and the API running locally, against a load of 5 concurrent simulated customers for 60 seconds. Each number comes from a **single run**, so small differences (for example in latency) should not be read as precise.

| Scenario | Requests | Failures | Requests/sec | p95 latency |
|---|---|---|---|---|
| Baseline (no migration) | 2,494 | 0 | 41.5 | 27 ms |
| Column rename while running (unsafe) | 420 | 120 (28.57%) | 6.8 | 2,087 ms |
| `ALTER TABLE` waiting behind an open transaction (unsafe) | 1,256 | 20 (1.59%) | 20.3 | 273 ms |
| Expand migration (safe) | 2,468 | 0 | 41.1 | 33 ms |
| Expand migration + dual-write trigger | 2,264 | 0 | 37.6 | 37 ms |
| Backfill running under load | 2,166 | 0 | 36.0 | 133 ms |

Checks after the backfill, all returning 0:

- no rows left with empty `first_name`
- no `full_name` differs from a snapshot taken before the backfill
- no row where `first_name`/`last_name` disagree with the splitter's output for its `full_name`

Backfill duration: _to be added_.

### What the unsafe runs showed

- **The rename** was instant in the database, but v1 kept asking for the old column, so all user creation failed until the change was undone. The failure rate understates the damage, because after the rename no more orders were attempted either.
- **The lock queue** produced no code errors. A harmless-looking `ADD COLUMN` waited for a lock, and every order insert queued behind it, which halved throughput and multiplied p95 latency tenfold. The 20 failures are probably requests that exceeded the client's 5-second timeout (not verified).

### Why the safe expand migration did not fail

It only added columns, so nothing v1 uses changed. Adding a column with a constant default is a metadata-only change on modern PostgreSQL, so the lock was held for milliseconds. The migration also sets `lock_timeout = '2s'`, so if it ever cannot get its lock quickly it gives up instead of holding up the queue. This run never had to wait, so `lock_timeout` was not exercised.

---

## Repository layout

```
app_v1/            FastAPI app, old schema (full_name)
app_v2/            FastAPI app, new schema (first_name, last_name, currency)
db/
  001_v1_schema.sql          runs automatically on first container start
  migrations/                run by hand, in order, never auto-run
    002_expand.sql           add the new columns (+ _down)
    003_split_function.sql   split_full_name()
    004_users_sync_trigger.sql   dual-write trigger (+ _down)
    005_trigger_backfill_flag.sql   trigger update: respect app.backfill (+ _down)
tools/
  seeds.py         seed 50,000 users and 150,000 orders
  load.py          load generator, records failures, latency, confirmed order ids
  backfill.py      throttled backfill worker
docker-compose.yml
```

## Running it locally

Requirements: Docker Desktop, Python 3.11+, Git.

```bash
# database
docker compose up -d

# python environment
python -m venv .venv
source .venv/Scripts/activate      # Git Bash on Windows
pip install "psycopg[binary]" psycopg_pool fastapi uvicorn faker requests

# seed the data
python tools/seeds.py

# run the apps (separate terminals)
cd app_v1 && uvicorn main:app --port 8001
cd app_v2 && uvicorn main:app --port 8002

# load test (separate terminal)
python tools/load.py
```

Run migrations by hand while the load test is running, for example:

```bash
docker compose exec -T postgres psql -U user -d appdb < db/migrations/002_expand.sql
```

The database credentials in `docker-compose.yml` are for local development only.

---

## Known limitations

- **Name splitting is a heuristic.** Titles stay attached to the first name (`Dr. Michelle`), and suffixes end up in the last name (`Kristen Duncan` / `Sr.`). Splitting a full name into parts is lossy and ambiguous; real systems often keep the original or ask users for the parts.
- **Single runs on a laptop.** Numbers are indicative. Docker is limited to 2 GB of memory. A proper benchmark would repeat each scenario several times and report a range.
- **No separate trigger on `orders`.** `currency` has a default of `USD`, v1 never reads it, and `amount_cents` is the same in both versions.
- **The backfill is throttled by a fixed pause**, not by measured database load.
- **`lock_timeout` has not yet been demonstrated failing a migration on purpose.**

## Roadmap

1. Record the v1/v2 cross-version checks (v2 write read by v1, and the reverse).
2. Phase 10: run the full migration under load, switch traffic to v2, perform a manual rollback, and verify that every confirmed order id still exists.
3. Nginx weighted routing (canary), Prometheus metrics, automatic rollback on error rate.
4. SQL migration linter in GitHub Actions (and a comparison with Squawk).
5. Control-room dashboard showing migration phase, traffic split, backfill progress, sync health and a rollback button.
6. Deploy to a cloud VM with Terraform.
7. Redo the same migration with pgroll and compare.
8. Stretch: audit-log based replay for severe corruption.

## Prior art

Existing tools cover parts of this problem and are worth comparing against: [pgroll](https://github.com/xataio/pgroll) for reversible expand/contract migrations, and [Squawk](https://github.com/sbdchd/squawk) for linting Postgres migrations. This project builds the mechanisms by hand to understand them.
