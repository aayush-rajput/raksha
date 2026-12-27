"""Live facts about a payment.

The SAME compute() is used to train the model and to score live payments, so the two
cannot drift apart. It only looks at what happened BEFORE the payment.
"""
import bisect
import itertools
import json
import os
from statistics import median

DAY = 86_400
FEATURES = ["amount", "amount_vs_usual", "new_receiver", "payer_history", "payer_count_10m",
            "payer_amount_24h", "receiver_senders_24h", "receiver_age_hours",
            "receiver_forward_ratio", "hour"]


class MemoryStore:
    """Keeps history in this program's memory."""

    def __init__(self):
        self.data, self.order = {}, itertools.count()

    def add(self, key, ts, item):
        bisect.insort(self.data.setdefault(key, []), (ts, next(self.order), item))

    def between(self, key, start, end):
        rows = self.data.get(key, [])
        low = bisect.bisect_left(rows, (start,))
        high = bisect.bisect_right(rows, (end, float("inf")))
        return [(ts, item) for ts, _, item in rows[low:high]]


class RedisStore:
    """Keeps history in Redis sorted sets, shared by every copy of the API."""

    def __init__(self, url, prefix="raksha:"):
        import redis

        self.redis = redis.Redis.from_url(url, decode_responses=True, socket_timeout=1)
        self.prefix = prefix

    def add(self, key, ts, item):
        self.redis.zadd(self.prefix + key, {json.dumps(item, sort_keys=True): ts})

    def between(self, key, start, end):
        rows = self.redis.zrangebyscore(self.prefix + key, start, end, withscores=True)
        return [(ts, json.loads(item)) for item, ts in rows]


def new_store():
    url = os.getenv("REDIS_URL")
    return RedisStore(url) if url else MemoryStore()


def record(store, p):
    """Remember a payment where money actually moved."""
    item = {"id": p["payment_id"], "amount": p["amount"]}
    store.add(f"out:{p['payer']}", p["ts"], {**item, "to": p["receiver"]})
    store.add(f"in:{p['receiver']}", p["ts"], {**item, "from": p["payer"]})


def compute(store, p):
    now, amount = p["ts"], p["amount"]
    sent = store.between(f"out:{p['payer']}", 0, now)
    received = store.between(f"in:{p['receiver']}", 0, now)
    forwarded = store.between(f"out:{p['receiver']}", now - DAY, now)

    usual = median(i["amount"] for _, i in sent) if sent else None
    recent_in = [i for ts, i in received if ts >= now - DAY]
    money_in = sum(i["amount"] for i in recent_in)
    money_out = sum(i["amount"] for _, i in forwarded)
    return {
        "amount": amount,
        "amount_vs_usual": amount / usual if usual else 1.0,
        "new_receiver": int(all(i["to"] != p["receiver"] for _, i in sent)),
        "payer_history": len(sent),
        "payer_count_10m": sum(1 for ts, _ in sent if ts >= now - 600),
        "payer_amount_24h": sum(i["amount"] for ts, i in sent if ts >= now - DAY),
        "receiver_senders_24h": len({i["from"] for i in recent_in}),
        "receiver_age_hours": (now - received[0][0]) / 3600 if received else 0.0,
        "receiver_forward_ratio": min(money_out / money_in, 2.0) if money_in else 0.0,
        "hour": int((now % DAY) // 3600),
    }
