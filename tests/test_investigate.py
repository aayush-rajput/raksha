from app import investigator, mules, seed

ANALYST = {"X-Token": "analyst-demo-token"}
BODY = {"payment_id": "c-001", "payer": "asha", "receiver": "stranger", "amount": 80_000}


def test_mule_is_found_and_shop_is_not():
    accounts = [m["account"] for m in mules.find(seed.demo_rows())]
    assert accounts == ["quick_cash_77"]


def test_report_cites_evidence(client):
    client.post("/payments", json=BODY)
    result = client.get("/analyst/cases/c-001/report", headers=ANALYST).json()
    assert "[E1]" in result["report"] and result["written_by"] == "template"


def test_invented_claims_are_rejected(client, monkeypatch):
    monkeypatch.setenv("LLM_URL", "http://example.invalid")
    monkeypatch.setattr(investigator, "ask_llm", lambda e, p: "The receiver has 57 complaints [E1].")
    client.post("/payments", json=BODY)
    result = client.get("/analyst/cases/c-001/report", headers=ANALYST).json()
    assert "57" not in result["report"]


def test_confirmed_scam_blocks_the_next_payment(client):
    client.post("/payments", json=BODY)
    client.post("/analyst/cases/c-001/verdict", json={"scam": True}, headers=ANALYST)
    again = client.post("/payments", json={**BODY, "payment_id": "c-002", "amount": 10}).json()
    assert again["status"] == "blocked"


def test_analyst_pages_need_a_token(client):
    assert client.get("/analyst/cases").status_code == 401
