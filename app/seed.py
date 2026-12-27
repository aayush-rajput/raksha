"""Demo history, dated relative to now, so the demo has someone to talk about."""
import time

from . import db

HOUR, DAY = 3600, 86_400


def demo_rows(now=None):
    now = now or time.time()
    rows = []

    def add(ago, payer, receiver, amount):
        rows.append({"payment_id": f"seed-{len(rows):03d}", "payer": payer, "receiver": receiver,
                     "amount": float(amount), "ts": now - ago})

    # Asha, a retired teacher, makes small regular payments
    for day in range(30, 0, -1):
        add(day * DAY, "asha", "kirana_store", 180 + (day % 5) * 20)
        if day % 7 == 0:
            add(day * DAY - HOUR, "asha", "pharmacy", 450)
    # A mule account: money arrives from strangers and leaves at once
    for i in range(6):
        add((8 - i) * HOUR, f"stranger{i}", "quick_cash_77", 9_000 + i * 1_500)
        add((8 - i) * HOUR - 600, "quick_cash_77", "exit_wallet_9", 8_500 + i * 1_400)
    return sorted(rows, key=lambda r: r["ts"])


def seed_database():
    """Refresh the demo history, so it is always recent."""
    with db.tx() as c:
        c.run("DELETE FROM payments WHERE payment_id LIKE ?", ("seed-%",))
        for row in demo_rows():
            c.run("INSERT INTO payments (payment_id, payer, receiver, amount, ts, status, reasons) "
                  "VALUES (?, ?, ?, ?, ?, 'allowed', '[]')",
                  (row["payment_id"], row["payer"], row["receiver"], row["amount"], row["ts"]))
