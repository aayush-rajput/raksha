def pay(client, pid="t-001", amount=200, receiver="kirana"):
    return client.post("/payments", json={"payment_id": pid, "payer": "asha",
                                          "receiver": receiver, "amount": amount})


def test_small_payment_is_allowed(client):
    assert pay(client).json()["status"] == "allowed"


def test_very_large_payment_is_held(client):
    body = pay(client, amount=80_000).json()
    assert body["status"] == "held"
    assert "large_amount" in body["reasons"]


def test_retry_gets_the_same_answer(client):
    assert pay(client).json() == pay(client).json()


def test_reusing_an_id_for_another_payment_is_refused(client):
    pay(client)
    assert pay(client, amount=999).status_code == 409


def test_negative_amount_is_refused(client):
    assert pay(client, amount=-5).status_code == 422
