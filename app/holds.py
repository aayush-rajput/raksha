"""What can happen to a held payment: cancel, approve, reject or expire."""
import time

from fastapi import APIRouter, Depends, HTTPException, Request

from . import auth, db, features

router = APIRouter()


def finish(payment_id, new_status, actor):
    """Move a payment out of 'held'. Only one caller can ever win."""
    row = db.get_payment(payment_id)
    if not row:
        raise HTTPException(404, "not found")
    if row["status"] == "held" and row["expires_at"] < time.time():
        new_status, actor = "expired", "system"
    with db.tx() as c:
        changed = c.run("UPDATE payments SET status = ? WHERE payment_id = ? AND status = 'held'",
                        (new_status, payment_id)).rowcount
        if changed:
            db.audit(c, actor, new_status, payment_id)
            db.publish(c, new_status, payment_id, status=new_status)
    if not changed:
        raise HTTPException(409, f"payment is already {db.get_payment(payment_id)['status']}")
    if new_status == "expired":
        raise HTTPException(409, "the hold expired, so the payment was not sent")
    return row, new_status


@router.post("/payments/{payment_id}/cancel")
def cancel(payment_id: str):
    _, status = finish(payment_id, "cancelled", "payer")
    return {"payment_id": payment_id, "status": status}


@router.post("/payments/{payment_id}/approve")
def approve(payment_id: str, request: Request, role=Depends(auth.require("trusted"))):
    row, status = finish(payment_id, "released", role)
    try:
        features.record(request.app.state.store, row)  # the money has now moved
    except Exception as error:
        print(f"Could not record live facts: {error}")
    return {"payment_id": payment_id, "status": status}


@router.post("/payments/{payment_id}/reject")
def reject(payment_id: str, role=Depends(auth.require("trusted"))):
    _, status = finish(payment_id, "cancelled", role)
    return {"payment_id": payment_id, "status": status}
