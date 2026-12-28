import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    """A fresh app with an empty database for every test."""
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("DATABASE_URL", os.getenv("TEST_DATABASE_URL", ""))
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "no-model"))
    monkeypatch.setenv("DEMO_SEED", "0")
    monkeypatch.setenv("REDIS_URL", "")
    monkeypatch.delenv("LLM_URL", raising=False)
    from app import db
    from app.api import app

    db.reset()
    with TestClient(app) as test_client:
        yield test_client
