from app import features


def test_counts_four_quick_payments():
    store = features.MemoryStore()
    for i in range(4):
        features.record(store, {"payment_id": f"q{i}", "payer": "asha", "receiver": "shop",
                                "amount": 100, "ts": 1000 + i * 60})
    now = {"payment_id": "next", "payer": "asha", "receiver": "shop", "amount": 100, "ts": 1300}
    facts = features.compute(store, now)
    assert facts["payer_count_10m"] == 4