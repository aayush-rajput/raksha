TRUSTED = {"X-Token": "trusted-demo-token"}


def held(client, pid="h-001"):
    body = {"payment_id": pid, "payer": "asha", "receiver": "stranger", "amount": 80_000}
    assert client.post("/payments", json=body).json()["status"] == "held"
    return pid


def test_warning_is_available_in_hindi(client):
    held(client)
    assert "बड़ी रकम" in client.get("/payments/h-001?lang=hi").json()["warnings"][0]


def test_only_the_trusted_person_can_approve(client):
    pid = held(client)
    assert client.post(f"/payments/{pid}/approve").status_code == 401
    assert client.post(f"/payments/{pid}/approve", headers=TRUSTED).json()["status"] == "released"


def test_a_cancelled_payment_cannot_be_approved(client):
    pid = held(client)
    client.post(f"/payments/{pid}/cancel")
    assert client.post(f"/payments/{pid}/approve", headers=TRUSTED).status_code == 409


def test_an_old_hold_expires(client):
    from app import db

    pid = held(client)
    with db.tx() as c:
        c.run("UPDATE payments SET expires_at = 0 WHERE payment_id = ?", (pid,))
    assert client.post(f"/payments/{pid}/approve", headers=TRUSTED).status_code == 409
    assert client.get(f"/payments/{pid}").json()["status"] == "expired"


def test_demo_page_loads(client):
    assert "Demo payment" in client.get("/").text
