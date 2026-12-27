def pay(client, amount):
    return client.post("/payments", json={"payment_id": "my-001", "payer": "asha",
                                          "receiver": "kirana", "amount": amount})


def test_exactly_50000_is_held(client):
    body = pay(client, 50000).json()
    assert body["status"] == "held"