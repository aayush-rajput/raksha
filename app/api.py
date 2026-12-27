"""The payment API.  Run:  uvicorn app.api:app --reload   then open /docs"""
import json
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from . import db, rules

HOLD_SECONDS = 30 * 60


class Payment(BaseModel):
    payment_id: str = Field(min_length=3, max_length=64)
    payer: str = Field(min_length=1, max_length=64)
    receiver: str = Field(min_length=1, max_length=64)
    amount: float = Field(gt=0, le=1_000_000)
    ts: float | None = None  # demo only: lets tests and replays set the time


@asynccontextmanager
async def lifespan(app):
    db.init()
    yield


app = FastAPI(title="Raksha", lifespan=lifespan)


def view(row):
    return {"payment_id": row["payment_id"], "status": row["status"],
            "reasons": json.loads(row["reasons"]), "amount": row["amount"],
            "payer": row["payer"], "receiver": row["receiver"]}


def repeat_of(old, payment):
    """A retried request gets the same answer. A different payment may not reuse the ID."""
    if (old["payer"], old["receiver"], old["amount"]) != (payment.payer, payment.receiver, payment.amount):
        raise HTTPException(409, "payment_id was already used for a different payment")
    return view(old)


def decide(payment):
    if db.is_blocked(payment["receiver"]):
        return "blocked", ["reported_account"]
    reasons = rules.check(payment)
    return ("held" if reasons else "allowed"), reasons


@app.post("/payments")
def pay(request: Payment):
    old = db.get_payment(request.payment_id)
    if old:
        return repeat_of(old, request)
    payment = request.model_dump()
    payment["ts"] = request.ts or time.time()
    status, reasons = decide(payment)
    row = {**payment, "status": status, "reasons": json.dumps(reasons),
           "expires_at": time.time() + HOLD_SECONDS if status == "held" else None}
    if not db.save_decision(row):
        return repeat_of(db.get_payment(request.payment_id), request)
    return view(row)


@app.get("/payments/{payment_id}")
def read(payment_id: str):
    row = db.get_payment(payment_id)
    if not row:
        raise HTTPException(404, "not found")
    return view(row)


@app.get("/health")
def health():
    return {"ok": True}
