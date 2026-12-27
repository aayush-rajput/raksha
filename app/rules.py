"""Plain, explainable checks. Each returns a reason code."""
LARGE_AMOUNT = 50_000


def check(payment, features=None):
    reasons = []
    if payment["amount"] >= LARGE_AMOUNT:
        reasons.append("large_amount")
    if not features:
        return reasons
    new = features["new_receiver"]
    if new and payment["amount"] >= 10_000:
        reasons.append("large_to_new_receiver")
    if features["payer_history"] >= 5 and features["amount_vs_usual"] >= 10:
        reasons.append("far_above_usual")
    if features["payer_count_10m"] >= 4:
        reasons.append("many_payments_quickly")
    if new and features["receiver_senders_24h"] >= 3 and features["receiver_forward_ratio"] >= 0.6:
        reasons.append("receiver_looks_like_mule")
    return reasons


# These rules hold a payment even when the model thinks it is fine.
STRONG = {"receiver_looks_like_mule"}
