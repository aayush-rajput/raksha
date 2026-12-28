"""Analyst screen: review held payments and record the truth."""
import json
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import auth, db, investigator, mules

router = APIRouter(prefix="/analyst", dependencies=[Depends(auth.require("analyst"))])


class Verdict(BaseModel):
    scam: bool


def need(payment_id):
    row = db.get_payment(payment_id)
    if not row:
        raise HTTPException(404, "not found")
    return row


@router.get("/cases")
def cases():
    """Flagged payments that no analyst has judged yet."""
    with db.tx() as c:
        return c.run(
            "SELECT p.payment_id, p.payer, p.receiver, p.amount, p.status, p.score FROM payments p "
            "LEFT JOIN feedback f ON f.payment_id = p.payment_id "
            "WHERE f.payment_id IS NULL AND p.reasons <> '[]' ORDER BY p.ts DESC LIMIT 100").fetchall()


@router.get("/cases/{payment_id}/report")
def report(payment_id: str):
    result = investigator.investigate(need(payment_id))
    with db.tx() as c:
        c.run("INSERT INTO reports VALUES (?, ?) ON CONFLICT (payment_id) DO UPDATE SET report = excluded.report",
              (payment_id, json.dumps(result)))
        db.audit(c, "investigator", "report", payment_id)
    return result


@router.post("/cases/{payment_id}/verdict")
def verdict(payment_id: str, body: Verdict):
    row = need(payment_id)
    with db.tx() as c:
        saved = c.run("INSERT INTO feedback VALUES (?, ?, ?) ON CONFLICT (payment_id) DO NOTHING",
                      (payment_id, int(body.scam), time.time())).rowcount
        if not saved:
            raise HTTPException(409, "this case was already judged")
        if body.scam:
            c.run("INSERT INTO blocklist VALUES (?) ON CONFLICT (receiver) DO NOTHING", (row["receiver"],))
            # A confirmed scam must not be released later
            c.run("UPDATE payments SET status = 'cancelled' WHERE payment_id = ? AND status = 'held'", (payment_id,))
        db.audit(c, "analyst", "scam" if body.scam else "genuine", payment_id)
    return {"payment_id": payment_id, "scam": body.scam}


@router.get("/mules")
def find_mules():
    with db.tx() as c:
        rows = c.run("SELECT payer, receiver, amount, ts FROM payments "
                     "WHERE status IN ('allowed', 'released')").fetchall()
    return mules.find(rows)
