"""Send saved events to a Redis Stream, and print an alert for each held payment.

Run beside the API (needs REDIS_URL):  python -m app.events
Events are saved in the database first (outbox), so none is lost if Redis is down.
An event can be delivered twice, so consumers must ignore repeats.
"""
import json
import os
import time

from . import db

STREAM, GROUP = "raksha:events", "alerts"


def publish_pending(redis, limit=100):
    with db.tx() as c:
        rows = c.run("SELECT event_id, payload FROM outbox WHERE sent = 0 ORDER BY ts LIMIT ?", (limit,)).fetchall()
    for row in rows:
        redis.xadd(STREAM, {"data": row["payload"]}, maxlen=10_000)
        with db.tx() as c:
            c.run("UPDATE outbox SET sent = 1 WHERE event_id = ?", (row["event_id"],))
    return len(rows)


def read_alerts(redis, seen):
    from redis.exceptions import ResponseError

    try:
        redis.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
    except ResponseError:
        pass  # the group already exists
    alerts = []
    # "0" = messages delivered before but not acknowledged, ">" = new ones
    for start in ("0", ">"):
        for _, messages in redis.xreadgroup(GROUP, "worker-1", {STREAM: start}, count=100) or []:
            for message_id, fields in messages:
                event = json.loads(fields["data"])
                if event["event_id"] not in seen and event.get("status") == "held":
                    alerts.append(event["payment_id"])
                seen.add(event["event_id"])
                redis.xack(STREAM, GROUP, message_id)
    return alerts


def main():
    from redis import Redis

    redis = Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
    db.init()
    seen = set()
    print("Worker running. Ctrl+C to stop.")
    while True:
        try:
            publish_pending(redis)
            for payment_id in read_alerts(redis, seen):
                print(f"ALERT: payment {payment_id} is on hold", flush=True)
        except Exception as error:
            print(f"Will retry: {error}", flush=True)
        time.sleep(1)


if __name__ == "__main__":
    main()
