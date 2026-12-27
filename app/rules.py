"""Plain, explainable checks. Each returns a reason code."""
LARGE_AMOUNT = 50_000


def check(payment):
    reasons = []
    if payment["amount"] >= LARGE_AMOUNT:
        reasons.append("large_amount")
    return reasons
