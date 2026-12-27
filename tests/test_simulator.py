from app.simulator import generate


def test_same_seed_gives_same_data():
    assert generate(users=50, days=10, campaigns=5) == generate(users=50, days=10, campaigns=5)


def test_payments_are_in_time_order_with_unique_ids():
    rows = generate(users=50, days=10, campaigns=5)
    assert [r["ts"] for r in rows] == sorted(r["ts"] for r in rows)
    assert len({r["payment_id"] for r in rows}) == len(rows)


def test_scams_are_rare_but_present():
    rows = generate()
    share = sum(r["label"] for r in rows) / len(rows)
    assert 0.005 < share < 0.08
