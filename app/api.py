"""The payment API.  Run:  uvicorn app.api:app --reload   then open /docs"""
import json
import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import analyst, db, features, holds, messages, model, rules, seed

HOLD_SECONDS = 30 * 60
STATS_LOCK = threading.Lock()


class Payment(BaseModel):
    payment_id: str = Field(min_length=3, max_length=64)
    payer: str = Field(min_length=1, max_length=64)
    receiver: str = Field(min_length=1, max_length=64)
    amount: float = Field(gt=0, le=1_000_000)
    ts: float | None = None  # demo only: lets tests and replays set the time


@asynccontextmanager
async def lifespan(app):
    db.init()
    if os.getenv("DEMO_SEED", "1") == "1":
        seed.seed_database()
    app.state.store = features.new_store()
    reload_history(app.state.store)
    app.state.model = model.load()
    app.state.challenger = model.load("challenger")  # scores silently, never decides
    app.state.stats = {"allowed": 0, "held": 0, "blocked": 0, "seconds": 0.0}
    yield


def reload_history(store):
    """Rebuild live facts from the database, so a restart forgets nothing."""
    with db.tx() as c:
        rows = c.run("SELECT payment_id, payer, receiver, amount, ts FROM payments "
                     "WHERE status IN ('allowed', 'released') ORDER BY ts").fetchall()
    try:
        for row in rows:
            features.record(store, row)
    except Exception as error:  # e.g. Redis is not running
        print(f"Live facts unavailable: {error}")


app = FastAPI(title="Raksha", lifespan=lifespan)
app.include_router(holds.router)
app.include_router(analyst.router)
WEB = Path(__file__).parent / "web"


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(WEB / "index.html")


@app.get("/review", include_in_schema=False)
def review():
    return FileResponse(WEB / "analyst.html")


def view(row, lang="en"):
    reasons = json.loads(row["reasons"])
    return {"payment_id": row["payment_id"], "status": row["status"], "reasons": reasons,
            "warnings": messages.warning(reasons, lang) if row["status"] in ("held", "blocked") else [], "amount": row["amount"],
            "payer": row["payer"], "receiver": row["receiver"]}


def repeat_of(old, payment, lang):
    """A retried request gets the same answer. A different payment may not reuse the ID."""
    if (old["payer"], old["receiver"], old["amount"]) != (payment.payer, payment.receiver, payment.amount):
        raise HTTPException(409, "payment_id was already used for a different payment")
    return view(old, lang)


def decide(payment):
    """Returns status, reasons, score, facts used and model version.

    Block: only accounts an analyst has confirmed. Hold: model or rules are worried.
    If the facts or the model are unavailable, simpler checks still run.
    """
    if db.is_blocked(payment["receiver"]):
        return "blocked", ["reported_account"], None, None, None
    try:
        facts = features.compute(app.state.store, payment)
    except Exception as error:
        print(f"Live facts unavailable: {error}")
        facts = None
    reasons = rules.check(payment, facts)
    model_, score = app.state.model, None
    if model_ and facts:
        score = model_.score(facts)
        risky = score >= model_.threshold
        if risky and not reasons:
            reasons = ["unusual_pattern"]
        held = risky or bool(rules.STRONG & set(reasons))
    else:
        held = bool(reasons)
    return ("held" if held else "allowed"), reasons, score, facts, model_.version if model_ else None


def shadow(facts):
    if not (app.state.challenger and facts):
        return None
    try:
        return app.state.challenger.score(facts)
    except Exception as error:  # the silent model must never affect a payment
        print(f"Challenger failed: {error}")
        return None


def remember(payment):
    try:
        features.record(app.state.store, payment)
    except Exception as error:
        print(f"Could not record live facts: {error}")


@app.post("/payments")
def pay(request: Payment, lang: str = "en"):
    old = db.get_payment(request.payment_id)
    if old:
        return repeat_of(old, request, lang)
    payment = request.model_dump()
    payment["ts"] = request.ts or time.time()
    started = time.perf_counter()
    status, reasons, score, facts, version = decide(payment)
    row = {**payment, "status": status, "reasons": json.dumps(reasons), "score": score,
           "features": json.dumps(facts), "model_version": version,
           "expires_at": time.time() + HOLD_SECONDS if status == "held" else None,
           "shadow_score": shadow(facts)}
    if not db.save_decision(row):
        return repeat_of(db.get_payment(request.payment_id), request, lang)
    if status == "allowed":
        remember(payment)
    with STATS_LOCK:
        app.state.stats[status] += 1
        app.state.stats["seconds"] += time.perf_counter() - started
    return view(row, lang)


@app.get("/payments/{payment_id}")
def read(payment_id: str, lang: str = "en"):
    row = db.get_payment(payment_id)
    if not row:
        raise HTTPException(404, "not found")
    return view(row, lang)


@app.get("/health")
def health():
    return {"ok": True, "model_loaded": app.state.model is not None}


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    stats = app.state.stats
    lines = [f'raksha_decisions_total{{status="{s}"}} {stats[s]}' for s in ("allowed", "held", "blocked")]
    lines.append(f"raksha_decision_seconds_sum {stats['seconds']:.4f}")
    return "\n".join(lines) + "\n"
