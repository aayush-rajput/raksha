"""Creates invented UPI-style payments: ordinary ones and scams.

Everything here is made up. See docs/scenarios.md for the stories behind it.
Run:  python -m app.simulator
"""
import csv
import random
from pathlib import Path

FIELDS = ["payment_id", "ts", "payer", "receiver", "amount", "label", "scenario"]
START = 1_750_000_000
DAY = 86_400
# Relative chance of a payment in each hour of the day (0 to 23).
HOURS = [1, 1, 1, 1, 1, 2, 4, 6, 8, 9, 9, 9, 10, 9, 8, 8, 9, 10, 11, 10, 8, 6, 4, 2]


def generate(seed=42, users=600, days=60, campaigns=110):
    rng = random.Random(seed)
    rows = []

    def add(ts, payer, receiver, amount, label=0, scenario="regular"):
        rows.append({"ts": round(ts, 2), "payer": payer, "receiver": receiver,
                     "amount": round(max(amount, 1.0), 2), "label": label,
                     "scenario": scenario})

    def moment(day):
        hour = rng.choices(range(24), weights=HOURS)[0]
        return START + day * DAY + hour * 3600 + rng.random() * 3600

    shops = [f"shop{i}" for i in range(80)]
    billers = [f"biller{i}" for i in range(12)]  # hospitals, colleges, landlords
    usual, payees = {}, {}
    for i in range(users):
        user = f"user{i}"
        usual[user] = rng.choice([150, 300, 600, 1200, 2500])
        payees[user] = rng.sample(shops, 6) + [f"user{rng.randrange(users)}" for _ in range(3)]

    # Everyday payments
    for day in range(days):
        for user in usual:
            for _ in range(rng.choices([0, 1, 2], weights=[5, 3, 1])[0]):
                receiver = rng.choice(payees[user]) if rng.random() < 0.9 else rng.choice(shops)
                add(moment(day), user, receiver, usual[user] * rng.lognormvariate(0, 0.7))

    # Ordinary payments to someone never paid before (auto driver, street stall)
    for _ in range(users * 4):
        payer = rng.choice(list(usual))
        add(moment(rng.randrange(days)), payer, f"stall{rng.randrange(10**6)}",
            usual[payer] * rng.lognormvariate(0, 0.9), scenario="new_receiver_genuine")

    # Genuine but unusual: large payments, often to a receiver the payer never used
    for _ in range(int(users * 0.7)):
        add(moment(rng.randrange(days)), rng.choice(list(usual)), rng.choice(billers),
            rng.uniform(8_000, 150_000), scenario="big_genuine")
    for _ in range(int(users * 0.3)):
        add(moment(rng.randrange(days)), rng.choice(list(usual)), f"newperson{rng.randrange(10**6)}",
            rng.uniform(5_000, 60_000), scenario="first_time_genuine")

    # Organisers: collect from many people, then pay a vendor
    for c in range(30):
        day, organiser = rng.randrange(days - 1), f"organiser{c}"
        base = moment(day)
        total = 0
        for payer in rng.sample(list(usual), rng.randint(5, 12)):
            share = rng.choice([200, 500, 1000, 2000])
            total += share
            add(base + rng.random() * 8 * 3600, payer, organiser, share, scenario="organiser_collect")
        add(base + 9 * 3600, organiser, f"vendor{c}", total * 0.95, scenario="organiser_pays")

    # Scams
    for c in range(campaigns):
        day = rng.randrange(days - 3)
        mule, next_hop = f"mule{c}", f"cashout{c}"
        if rng.random() < 0.35:  # a rented account with a normal-looking past
            mule = f"user{rng.randrange(users)}"
        one_off = rng.random() < 0.25
        kind = rng.choice(["fake_police", "fake_refund", "fake_investment"])
        victims = rng.sample([u for u in usual if u != mule], 1 if one_off else rng.randint(2, 8))
        start = moment(day)
        for victim in victims:
            ts = start + rng.random() * DAY
            if kind == "fake_police":
                amounts = [rng.uniform(5_000, 150_000)]
            elif kind == "fake_refund":
                amounts = [usual[victim] * rng.uniform(0.3, 6)]
            else:
                first = rng.uniform(2_000, 10_000)
                amounts = [first, first * 2.5, first * 6]
            for step, amount in enumerate(amounts):
                paid_at = ts + step * rng.uniform(3_600, DAY / 2)
                add(paid_at, victim, mule, amount, 1, kind)
                if not one_off and rng.random() < 0.85:
                    delay = rng.uniform(300, 3600) if rng.random() < 0.75 else rng.uniform(DAY, 2 * DAY)
                    add(paid_at + delay, mule, next_hop,
                        amount * rng.uniform(0.8, 0.98), 1, "mule_forward")

    rows.sort(key=lambda r: r["ts"])
    for number, row in enumerate(rows, 1):
        row["payment_id"] = f"p{number:07d}"
    return rows


def save(rows, path="data/payments.csv"):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    data = generate()
    save(data)
    scams = sum(r["label"] for r in data)
    print(f"Saved {len(data)} payments to data/payments.csv ({scams} scam, {scams / len(data):.1%})")
