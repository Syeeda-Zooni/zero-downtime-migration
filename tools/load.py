import time
import threading
import uuid
import json
import requests

BASE = "http://localhost:8001"
DURATION = 60      # seconds to run
WORKERS = 5        # simulated customers running at the same time
PAUSE = 0.2        # rest between each customer's loops

results = []             # one entry per request: (status_code, seconds)
confirmed_orders = []    # order ids the API told us it saved
lock = threading.Lock()  # stops threads writing to the lists at the same moment


def record(status, seconds):
    with lock:
        results.append((status, seconds))


def worker(stop_time):
    s = requests.Session()
    while time.time() < stop_time:
        # 1) create a user
        email = f"load-{uuid.uuid4().hex}@example.com"
        user_id = None
        t = time.time()
        try:
            r = s.post(f"{BASE}/users",
                       json={"full_name": "Load Test", "email": email}, timeout=5)
            status = r.status_code
            if status == 201:
                user_id = r.json()["id"]
        except requests.RequestException:
            status = 0   # 0 means the request never got an answer
        record(status, time.time() - t)

        # 2) create an order for that user
        if user_id:
            t = time.time()
            try:
                r = s.post(f"{BASE}/orders",
                           json={"user_id": user_id, "amount_cents": 1999}, timeout=5)
                status = r.status_code
                if status == 201:
                    with lock:
                        confirmed_orders.append(r.json()["id"])
            except requests.RequestException:
                status = 0
            record(status, time.time() - t)

        time.sleep(PAUSE)


stop_time = time.time() + DURATION
threads = [threading.Thread(target=worker, args=(stop_time,)) for _ in range(WORKERS)]
start = time.time()
for th in threads:
    th.start()
for th in threads:
    th.join()
elapsed = time.time() - start

total = len(results)
failures = sum(1 for status, _ in results if status != 201)
latencies = sorted(sec for _, sec in results)
p95 = latencies[int(0.95 * len(latencies))] if latencies else 0

print(f"requests sent : {total}")
print(f"failures      : {failures} ({100 * failures / max(total, 1):.2f}%)")
print(f"requests/sec  : {total / elapsed:.1f}")
print(f"p95 latency   : {p95 * 1000:.0f} ms")
print(f"orders saved  : {len(confirmed_orders)}")

with open("tools/confirmed_orders.json", "w") as f:
    json.dump(confirmed_orders, f)