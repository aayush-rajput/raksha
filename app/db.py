"""Small database layer. Uses SQLite by default, PostgreSQL if DATABASE_URL is set."""
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

TABLES = ["payments", "audit", "reports", "feedback", "blocklist", "outbox"]
SCHEMA = [
    """CREATE TABLE IF NOT EXISTS payments (
        payment_id TEXT PRIMARY KEY, payer TEXT, receiver TEXT, amount DOUBLE PRECISION,
        ts DOUBLE PRECISION, status TEXT, score DOUBLE PRECISION, reasons TEXT,
        features TEXT, model_version TEXT, shadow_score DOUBLE PRECISION,
        expires_at DOUBLE PRECISION)""",
    "CREATE TABLE IF NOT EXISTS audit (ts DOUBLE PRECISION, actor TEXT, action TEXT, payment_id TEXT)",
    "CREATE TABLE IF NOT EXISTS reports (payment_id TEXT PRIMARY KEY, report TEXT)",
    "CREATE TABLE IF NOT EXISTS feedback (payment_id TEXT PRIMARY KEY, label INTEGER, ts DOUBLE PRECISION)",
    "CREATE TABLE IF NOT EXISTS blocklist (receiver TEXT PRIMARY KEY)",
    "CREATE TABLE IF NOT EXISTS outbox (event_id TEXT PRIMARY KEY, payload TEXT, sent INTEGER, ts DOUBLE PRECISION)",
]


class Conn:
    def __init__(self, raw, mark):
        self.raw, self.mark = raw, mark

    def run(self, sql, params=()):
        return self.raw.execute(sql.replace("?", self.mark), params)


@contextmanager
def tx():
    """One transaction: everything inside is saved together, or not at all."""
    url = os.getenv("DATABASE_URL", "")
    if url.startswith("postgres"):
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(url, row_factory=dict_row) as raw:
            yield Conn(raw, "%s")
        return
    path = Path(os.getenv("SQLITE_PATH", "data/raksha.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = sqlite3.connect(path, timeout=15)
    raw.execute("PRAGMA journal_mode=WAL")  # lets readers work while one request writes
    raw.row_factory = lambda cur, row: {d[0]: v for d, v in zip(cur.description, row)}
    try:
        with raw:
            yield Conn(raw, "?")
    finally:
        raw.close()


def init():
    with tx() as c:
        for statement in SCHEMA:
            c.run(statement)


def get_payment(payment_id):
    with tx() as c:
        return c.run("SELECT * FROM payments WHERE payment_id = ?", (payment_id,)).fetchone()


def audit(c, actor, action, payment_id):
    c.run("INSERT INTO audit VALUES (?, ?, ?, ?)", (time.time(), actor, action, payment_id))


def publish(c, kind, payment_id, **data):
    """Write an event in the SAME transaction as the change (the 'outbox' pattern)."""
    event = {"event_id": uuid.uuid4().hex, "kind": kind, "payment_id": payment_id, **data}
    c.run("INSERT INTO outbox VALUES (?, ?, 0, ?)", (event["event_id"], json.dumps(event), time.time()))


def save_decision(row):
    """Save a new payment. Returns False if this payment_id already exists."""
    columns = list(row)
    sql = (f"INSERT INTO payments ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))}) "
           "ON CONFLICT (payment_id) DO NOTHING")
    with tx() as c:
        if c.run(sql, tuple(row.values())).rowcount == 0:
            return False
        audit(c, "system", row["status"], row["payment_id"])
        publish(c, "decision", row["payment_id"], status=row["status"])
    return True


def is_blocked(receiver):
    with tx() as c:
        return c.run("SELECT 1 AS found FROM blocklist WHERE receiver = ?", (receiver,)).fetchone() is not None


def reset():
    """Delete everything. Used by tests only."""
    with tx() as c:
        for table in TABLES:
            c.run(f"DROP TABLE IF EXISTS {table}")
    init()
