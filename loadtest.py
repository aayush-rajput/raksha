"""Send many payments and report speed.  Start the API first, then:
    python loadtest.py --requests 2000 --concurrency 20
"""
import argparse
import asyncio
import random
import time
import uuid

import httpx


async def main(url, total, concurrency):
    times, errors = [], 0
    queue = iter(range(total))

    async def worker(client):
        nonlocal errors
        for _ in queue:
            body = {"payment_id": "load-" + uuid.uuid4().hex, "payer": f"load{random.randrange(500)}",
                    "receiver": f"shop{random.randrange(80)}", "amount": random.randrange(50, 3000)}
            started = time.perf_counter()
            try:
                (await client.post("/payments", json=body)).raise_for_status()
                times.append((time.perf_counter() - started) * 1000)
            except httpx.HTTPError:
                errors += 1

    async with httpx.AsyncClient(base_url=url, timeout=30) as client:
        started = time.perf_counter()
        await asyncio.gather(*(worker(client) for _ in range(concurrency)))
        elapsed = time.perf_counter() - started

    times.sort()
    print(f"requests: {total}  concurrency: {concurrency}  errors: {errors}")
    if times:
        print(f"throughput: {len(times) / elapsed:.0f} requests/sec")
        for p in (50, 95, 99):
            print(f"p{p}: {times[min(len(times) - 1, len(times) * p // 100)]:.1f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--requests", type=int, default=2000)
    parser.add_argument("--concurrency", type=int, default=20)
    args = parser.parse_args()
    asyncio.run(main(args.url, args.requests, args.concurrency))
