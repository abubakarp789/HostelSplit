from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import os
import pytest
from fastapi.testclient import TestClient

import app.db.firestore_client as fc
from app.main import app
from app.security.tokens import generate_capability_token, generate_short_id, hash_token
from app.services.summary import PKT_TZ
from tools.measure_household_size import build_synthetic_full_cap_doc

pytestmark = pytest.mark.skipif(
    os.getenv("HOSTELSPLIT_RUN_INTEGRATION") != "1",
    reason="Set HOSTELSPLIT_RUN_INTEGRATION=1 to run live (default) Firestore integration tests via ADC.",
)


@pytest.fixture
def live_firestore_tracker(monkeypatch):
    """Ensure real Firestore ADC client, force 'test-' household IDs, and delete created docs."""
    fc.get_firestore_client.cache_clear()
    created_ids: list[str] = []

    def _prefixed_id(length: int = 12) -> str:
        if length == 12:
            return f"test-{generate_short_id(7)}"
        return generate_short_id(length)

    monkeypatch.setattr(fc, "generate_short_id", _prefixed_id)

    try:
        yield created_ids
    finally:
        db = fc.get_firestore_client()
        for hid in created_ids:
            try:
                db.collection("households").document(hid).delete()
            except Exception:
                pass


def _create_live_household(client: TestClient, created_ids: list[str], name: str, members: list[str]):
    res = client.post("/api/households", json={"name": name, "member_names": members})
    assert res.status_code == 201
    data = res.json()
    assert data["household_id"].startswith("test-")
    created_ids.append(data["household_id"])
    return data["household_id"], data["token"], data["members"]


def test_integration_household_isolation(live_firestore_tracker):
    client = TestClient(app)
    h_a, tok_a, mem_a = _create_live_household(client, live_firestore_tracker, "Test Iso A", ["Ali", "Bilal"])
    h_b, tok_b, mem_b = _create_live_household(client, live_firestore_tracker, "Test Iso B", ["Zara", "Omar"])
    ali_a, bilal_a = mem_a[0]["id"], mem_a[1]["id"]
    zara_b = mem_b[0]["id"]
    today_pkt = datetime.now(PKT_TZ).date().isoformat()

    # Missing token and wrong token -> neutral 404
    assert client.get(f"/api/households/{h_a}").status_code == 404
    assert client.get(f"/api/households/{h_a}", headers={"Authorization": "Bearer wrong-token"}).status_code == 404
    assert (
        client.post(
            f"/api/households/{h_a}/expenses",
            json={
                "title": "No Auth",
                "payer_id": ali_a,
                "amount_paisa": 1000,
                "expense_date": today_pkt,
                "participant_ids": [ali_a, bilal_a],
            },
        ).status_code
        == 404
    )

    # Cross-household member ID in participant_ids and payer_id -> 422
    headers_a = {"Authorization": f"Bearer {tok_a}"}
    r_bad_part = client.post(
        f"/api/households/{h_a}/expenses",
        headers=headers_a,
        json={
            "title": "Cross Participant",
            "payer_id": ali_a,
            "amount_paisa": 1000,
            "expense_date": today_pkt,
            "participant_ids": [ali_a, zara_b],
        },
    )
    assert r_bad_part.status_code == 422

    r_bad_payer = client.post(
        f"/api/households/{h_a}/expenses",
        headers=headers_a,
        json={
            "title": "Cross Payer",
            "payer_id": zara_b,
            "amount_paisa": 1000,
            "expense_date": today_pkt,
            "participant_ids": [ali_a, bilal_a],
        },
    )
    assert r_bad_payer.status_code == 422

    # Confirm zero cross-household mutation on A or B
    snap_a = client.get(f"/api/households/{h_a}", headers=headers_a).json()
    snap_b = client.get(f"/api/households/{h_b}", headers={"Authorization": f"Bearer {tok_b}"}).json()
    assert snap_a["expenses"] == []
    assert snap_b["expenses"] == []


def test_integration_concurrent_expense_append(live_firestore_tracker):
    setup_client = TestClient(app)
    hid, token, members = _create_live_household(
        setup_client, live_firestore_tracker, "Test Concurrent", ["Ali", "Bilal", "Hina"]
    )
    ali, bilal, hina = [m["id"] for m in members]
    today_pkt = datetime.now(PKT_TZ).date().isoformat()
    headers = {"Authorization": f"Bearer {token}"}

    payloads = [
        {
            "title": "Concurrent Tea",
            "payer_id": ali,
            "amount_paisa": 30_000,
            "expense_date": today_pkt,
            "participant_ids": [ali, bilal, hina],
        },
        {
            "title": "Concurrent Milk",
            "payer_id": bilal,
            "amount_paisa": 60_000,
            "expense_date": today_pkt,
            "participant_ids": [ali, bilal, hina],
        },
    ]

    def _post_expense(payload):
        with TestClient(app) as thread_client:
            return thread_client.post(f"/api/households/{hid}/expenses", headers=headers, json=payload)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_post_expense, payloads))

    assert [r.status_code for r in results] == [201, 201]

    final_snap = setup_client.get(f"/api/households/{hid}", headers=headers).json()
    titles = {e["title"] for e in final_snap["expenses"]}
    assert titles == {"Concurrent Tea", "Concurrent Milk"}
    assert final_snap["total_expenses_paisa"] == 90_000
    assert sum(final_snap["balances"].values()) == 0


def test_integration_sample_household_twice_gives_two_separate_docs(live_firestore_tracker):
    client = TestClient(app)
    r1 = client.post("/api/households/sample")
    r2 = client.post("/api/households/sample")
    assert r1.status_code == 201
    assert r2.status_code == 201
    d1, d2 = r1.json(), r2.json()
    assert d1["household_id"].startswith("test-")
    assert d2["household_id"].startswith("test-")
    live_firestore_tracker.extend([d1["household_id"], d2["household_id"]])

    assert d1["household_id"] != d2["household_id"]
    assert d1["token"] != d2["token"]
    assert d1["is_sample"] is True
    assert d2["is_sample"] is True

    # Delete sample 1 and confirm sample 2 still works independently
    assert client.delete(f"/api/households/{d1['household_id']}", headers={"Authorization": f"Bearer {d1['token']}"}).status_code == 204
    assert client.get(f"/api/households/{d1['household_id']}", headers={"Authorization": f"Bearer {d1['token']}"}).status_code == 404
    assert client.get(f"/api/households/{d2['household_id']}", headers={"Authorization": f"Bearer {d2['token']}"}).status_code == 200


def test_integration_full_cap_doc_write_and_read_succeeds(live_firestore_tracker):
    raw_id, doc = build_synthetic_full_cap_doc()
    hid = f"test-{raw_id[:7]}"
    raw_token = generate_capability_token()
    doc["id"] = hid
    doc["token_hash"] = hash_token(raw_token)
    live_firestore_tracker.append(hid)

    db = fc.get_firestore_client()
    db.collection("households").document(hid).create(doc)

    client = TestClient(app)
    res = client.get(f"/api/households/{hid}", headers={"Authorization": f"Bearer {raw_token}"})
    assert res.status_code == 200
    snap = res.json()
    assert len(snap["members"]) == 8
    assert len(snap["expenses"]) == 200
    assert len(snap["repayments"]) == 200
    assert sum(snap["balances"].values()) == 0
