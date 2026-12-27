from app import features, simulator, train


def payment(pid, ts, receiver="shop", amount=100.0):
    return {"payment_id": pid, "payer": "a", "receiver": receiver, "amount": amount, "ts": ts}


def test_facts_never_look_into_the_future():
    store = features.MemoryStore()
    features.record(store, payment("later", 5_000, amount=90_000))
    facts = features.compute(store, payment("now", 1_000))
    assert facts["payer_history"] == 0


def test_training_and_live_facts_match():
    rows = simulator.generate(users=40, days=10, campaigns=5)
    trained = train.build_dataset(rows)
    live = features.MemoryStore()
    for row, (expected, _) in zip(rows[:200], trained):
        assert features.compute(live, row) == expected
        features.record(live, row)


def test_trained_model_stops_a_scam_and_allows_normal(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_DIR", str(tmp_path))
    from app import model

    train.train()
    loaded = model.load()
    store = features.MemoryStore()
    for i in range(20):
        features.record(store, payment(f"h{i}", i * 86_400, amount=200.0))
    normal = features.compute(store, payment("n", 21 * 86_400, amount=200.0))
    scam = features.compute(store, payment("s", 21 * 86_400, receiver="stranger", amount=80_000.0))
    assert loaded.score(scam) > loaded.score(normal)
    assert loaded.score(normal) < loaded.threshold
