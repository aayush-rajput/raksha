"""Runs only if TEST_REDIS_URL is set. WARNING: it empties that Redis database."""
import os

import pytest

from app import events, features

pytestmark = pytest.mark.skipif(not os.getenv("TEST_REDIS_URL"), reason="TEST_REDIS_URL not set")


def test_redis_gives_the_same_facts_as_memory():
    redis_store = features.RedisStore(os.environ["TEST_REDIS_URL"])
    redis_store.redis.flushdb()
    memory = features.MemoryStore()
    for i in range(5):
        p = {"payment_id": f"p{i}", "payer": "a", "receiver": "b", "amount": 100.0 * (i + 1), "ts": 1000.0 + i}
        assert features.compute(redis_store, p) == features.compute(memory, p)
        features.record(redis_store, p)
        features.record(memory, p)


def test_events_reach_the_stream_once(client):
    from redis import Redis

    redis = Redis.from_url(os.environ["TEST_REDIS_URL"], decode_responses=True)
    redis.flushdb()
    client.post("/payments", json={"payment_id": "e-001", "payer": "a", "receiver": "b", "amount": 90_000})
    assert events.publish_pending(redis) == 1
    assert events.publish_pending(redis) == 0
    assert events.read_alerts(redis, set()) == ["e-001"]
