import os, tempfile
os.environ.setdefault("DORMANCY_DB", os.path.join(tempfile.mkdtemp(prefix="dorm-api-"), "test.db"))

from fastapi.testclient import TestClient

from dormancy.api import app

client = TestClient(app)


def test_seed_and_overview():
    seed = client.post("/api/seed").json()
    assert seed["inserted"] > 0
    data = client.get("/api/overview").json()
    assert data["totals"]["items"] > 0
    assert data["totals"]["reportable"] > 0
    assert data["totals"]["unconfigured"] > 0


def test_items_and_rules():
    items = client.get("/api/items?status=dormant").json()["items"]
    assert items and all(i["status"] == "dormant" for i in items)
    rules = client.get("/api/rules").json()
    assert set(rules["rules"]) == {"CA", "TX", "FL"}
    assert "NY" in rules["unconfigured"]


def test_letter_flow_and_filings():
    due = client.get("/api/items?status=due_diligence").json()["items"]
    assert due, "expected at least one item in the due diligence window"
    created = client.post(f"/api/items/{due[0]['id']}/letter").json()
    assert created["id"]
    sent = client.post(f"/api/letters/{created['id']}/mark", json={"action": "sent"}).json()
    assert sent["action"] == "sent"
    cycles = client.get("/api/filings").json()["cycles"]
    assert cycles and cycles[0]["state"] in {"CA", "TX", "FL"}
    export = client.get("/api/filings/FL/naupa")
    assert export.status_code == 200 and "owner_name" in export.text
