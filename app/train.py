"""Train the risk model.  Run:  python -m app.train

Data is split by TIME: learn from the past, choose the threshold on the middle part,
and report results on the latest part, which the model has never seen.
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from . import features, rules, simulator

FRICTION_COST = 500  # assumed cost, in rupees, of wrongly pausing a genuine payment


def build_dataset(rows):
    store = features.MemoryStore()
    table = []
    for row in rows:  # already in time order
        table.append((features.compute(store, row), row))
        features.record(store, row)
    return table


def to_arrays(table):
    x = np.array([[f[name] for name in features.FEATURES] for f, _ in table], dtype=float)
    y = np.array([row["label"] for _, row in table])
    amount = np.array([row["amount"] for _, row in table])
    return x, y, amount


def pick_threshold(scores, y, amount):
    """Choose the cut-off that loses the least money."""
    def cost(t):
        missed = amount[(y == 1) & (scores < t)].sum()
        false_alarms = ((y == 0) & (scores >= t)).sum()
        return missed + FRICTION_COST * false_alarms

    return float(min(np.linspace(0.02, 0.98, 97), key=cost))


def report(flagged, y, amount, table):
    caught = flagged & (y == 1)
    victim = np.array([row["label"] == 1 and row["scenario"] != "mule_forward" for _, row in table])
    return {
        "precision": round(float(caught.sum() / max(flagged.sum(), 1)), 3),
        "recall": round(float(caught.sum() / max(y.sum(), 1)), 3),
        "victim_payments_caught": round(float((flagged & victim).sum() / max(victim.sum(), 1)), 3),
        "false_alarm_rate": round(float((flagged & (y == 0)).sum() / max((y == 0).sum(), 1)), 4),
        "scam_money_caught": round(float(amount[caught].sum() / max(amount[y == 1].sum(), 1)), 3),
    }


def analyst_labels():
    """Payments an analyst has judged, so the next model can learn from them."""
    from . import db

    db.init()
    with db.tx() as c:
        rows = c.run("SELECT p.features, f.label FROM payments p JOIN feedback f "
                     "ON f.payment_id = p.payment_id").fetchall()
    decoded = [(json.loads(r["features"] or "null"), r["label"]) for r in rows]
    return [(f, label) for f, label in decoded if f]


def train(name="model", seed=42, extra=()):
    import lightgbm as lgb

    table = build_dataset(simulator.generate())
    a, b = int(len(table) * 0.6), int(len(table) * 0.8)
    x, y, amount = to_arrays(table)
    x_train, y_train = x[:a], y[:a]
    if extra:  # analyst-labelled payments: (features, label)
        x_train = np.vstack([x_train, [[f[n] for n in features.FEATURES] for f, _ in extra]])
        y_train = np.concatenate([y_train, [label for _, label in extra]])

    model = lgb.train(
        {"objective": "binary", "learning_rate": 0.03, "num_leaves": 15, "min_data_in_leaf": 50,
         "seed": seed, "deterministic": True, "force_row_wise": True, "verbose": -1},
        lgb.Dataset(x_train, label=y_train, feature_name=features.FEATURES),
        num_boost_round=250,
    )
    threshold = pick_threshold(model.predict(x[a:b]), y[a:b], amount[a:b])

    test = table[b:]
    rule_flags = np.array([bool(rules.check(row, f)) for f, row in test])
    results = {
        "test_payments": len(test),
        "test_scam_payments": int(y[b:].sum()),
        "rules_only": report(rule_flags, y[b:], amount[b:], test),
        "model": report(model.predict(x[b:]) >= threshold, y[b:], amount[b:], test),
        "note": "Simulated data. These numbers do not describe real-world performance.",
    }

    folder = Path(os.getenv("MODEL_DIR", "models"))
    folder.mkdir(parents=True, exist_ok=True)
    model.save_model(str(folder / f"{name}.txt"))
    meta = {"threshold": threshold, "version": f"{name}-{int(time.time())}"}
    (folder / f"{name}.json").write_text(json.dumps(meta))
    (folder / f"{name}-metrics.json").write_text(json.dumps(results, indent=2))
    return meta, results


if __name__ == "__main__":
    if "--challenger" in sys.argv:
        meta, results = train("challenger", seed=7, extra=analyst_labels())
    else:
        meta, results = train()
    print("Threshold:", round(meta["threshold"], 2))
    print(json.dumps(results, indent=2))
