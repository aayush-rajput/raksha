"""Compare the live model with the silent 'challenger' on analyst-judged payments.

Run:  python -m app.compare
Promote the challenger by hand only if it does better on enough cases.
"""
from . import db, model


def compare():
    champion, challenger = model.load("model"), model.load("challenger")
    with db.tx() as c:
        rows = c.run("SELECT p.score, p.shadow_score, f.label FROM payments p JOIN feedback f "
                     "ON f.payment_id = p.payment_id WHERE p.shadow_score IS NOT NULL").fetchall()
    result = {"cases": len(rows)}
    if champion and challenger:
        for name, column, m in (("champion", "score", champion), ("challenger", "shadow_score", challenger)):
            result[name + "_mistakes"] = sum((r[column] >= m.threshold) != bool(r["label"]) for r in rows)
    return result


if __name__ == "__main__":
    db.init()
    print(compare())
