"""What happens when parts break, and when the same request arrives many times at once."""
from concurrent.futures import ThreadPoolExecutor

BODY = {"payment_id": "f-001", "payer": "asha", "receiver": "shop", "amount": 200}


def test_payments_still_work_if_live_facts_are_down(client, monkeypatch):
    def broken(*args):
        raise ConnectionError("Redis is down")

    monkeypatch.setattr(client.app.state.store, "between", broken)
    assert client.post("/payments", json=BODY).json()["status"] == "allowed"
    large = {**BODY, "payment_id": "f-002", "amount": 90_000}
    assert client.post("/payments", json=large).json()["status"] == "held"


def test_twenty_copies_of_one_request_are_saved_once(client):
    from app import db

    with ThreadPoolExecutor(10) as pool:
        replies = list(pool.map(lambda _: client.post("/payments", json=BODY).json()["status"], range(20)))
    assert set(replies) == {"allowed"}
    with db.tx() as c:
        assert c.run("SELECT COUNT(*) AS n FROM audit WHERE payment_id = 'f-001'").fetchone()["n"] == 1


def test_every_decision_leaves_an_event_to_send(client):
    from app import db

    client.post("/payments", json=BODY)
    with db.tx() as c:
        assert c.run("SELECT COUNT(*) AS n FROM outbox WHERE sent = 0").fetchone()["n"] == 1


def test_metrics_count_decisions(client):
    client.post("/payments", json=BODY)
    assert 'status="allowed"} 1' in client.get("/metrics").text
