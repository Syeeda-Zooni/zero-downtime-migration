import time
import psycopg

BATCH_SIZE = 500
PAUSE = 0.2          # seconds to rest between batches
REPORT_EVERY = 10    # print progress every N batches

BATCH_SQL = """
WITH batch AS (
    SELECT id,
           (split_full_name(full_name)).first_part AS f,
           (split_full_name(full_name)).last_part  AS l
    FROM users
    WHERE first_name IS NULL
    ORDER BY id
    LIMIT %s
    FOR UPDATE SKIP LOCKED
)
UPDATE users u
SET first_name = b.f,
    last_name  = b.l
FROM batch b
WHERE u.id = b.id
"""

conn = psycopg.connect(
    host="localhost", port=5432, user="user", password="password",
    dbname="appdb", autocommit=True,
)

total = conn.execute("SELECT count(*) FROM users WHERE first_name IS NULL").fetchone()[0]
print(f"rows to backfill: {total}")

done = 0
batches = 0
start = time.time()

while True:
    with conn.transaction():
        conn.execute("SET LOCAL app.backfill = 'on'")
        n = conn.execute(BATCH_SQL, (BATCH_SIZE,)).rowcount

    if n == 0:
        # nothing updated: either we're finished, or the rest were locked by someone else
        remaining = conn.execute(
            "SELECT count(*) FROM users WHERE first_name IS NULL"
        ).fetchone()[0]
        if remaining == 0:
            break
        time.sleep(1)   # some rows were busy, try again shortly
        continue

    done += n
    batches += 1
    if batches % REPORT_EVERY == 0:
        pct = 100 * done / total
        print(f"{done} of {total} ({pct:.0f}%)")
    time.sleep(PAUSE)

elapsed = time.time() - start
print(f"done: {done} rows in {elapsed:.1f}s ({batches} batches)")
conn.close()