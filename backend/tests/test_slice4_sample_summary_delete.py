from datetime import datetime
from unittest.mock import patch

from conftest import FakeDocRef
from fastapi.testclient import TestClient

from app.main import app


def test_sample_households_isolated_and_seeded_correctly(fake_db):
    client = TestClient(app)

    res_a = client.post("/api/households/sample")
    res_b = client.post("/api/households/sample")
    assert res_a.status_code == 201
    assert res_b.status_code == 201

    a = res_a.json()
    b = res_b.json()

    # Two distinct disposable sample households with distinct tokens
    assert a["household_id"] != b["household_id"]
    assert a["token"] != b["token"]
    assert a["is_sample"] is True
    assert b["is_sample"] is True

    ali_a, bilal_a, hina_a = [m["id"] for m in a["members"]]
    assert [m["display_name"] for m in a["members"]] == ["Ali", "Bilal", "Hina"]
    assert [m["join_order"] for m in a["members"]] == [1, 2, 3]
    assert a["balances"] == {ali_a: 90_000, bilal_a: -40_000, hina_a: -50_000}
    assert a["suggested_transfers"] == [
        {"sender_id": bilal_a, "recipient_id": ali_a, "amount_paisa": 40_000},
        {"sender_id": hina_a, "recipient_id": ali_a, "amount_paisa": 50_000},
    ]
    assert a["total_expenses_paisa"] == 420_000
    assert a["total_repayments_paisa"] == 50_000

    # Summary checks on sample A
    summary = a["whatsapp_summary"]
    assert a["token"] not in summary
    assert "#token=" not in summary
    assert "PKT" in summary
    assert "Recorded expenses: PKR 4,200" in summary
    assert "Recorded repayments: PKR 500" in summary
    assert "Ali gets back PKR 900" in summary
    assert "Bilal owes PKR 400" in summary
    assert "Hina owes PKR 500" in summary
    assert "Bilal → Ali: PKR 400\nHina → Ali: PKR 500" in summary
    assert "Repayments are manually recorded. HostelSplit does not transfer money." in summary

    # Editing sample A does not affect sample B
    edit_res = client.post(
        f"/api/households/{a['household_id']}/expenses",
        headers={"Authorization": f"Bearer {a['token']}"},
        json={
            "title": "Water",
            "payer_id": ali_a,
            "amount_paisa": 30_000,
            "expense_date": a["expenses"][0]["expense_date"],
            "participant_ids": [ali_a, bilal_a, hina_a],
        },
    )
    assert edit_res.status_code == 201
    assert edit_res.json()["total_expenses_paisa"] == 450_000

    get_b = client.get(
        f"/api/households/{b['household_id']}",
        headers={"Authorization": f"Bearer {b['token']}"},
    )
    assert get_b.status_code == 200
    ali_b, bilal_b, hina_b = [m["id"] for m in get_b.json()["members"]]
    assert get_b.json()["total_expenses_paisa"] == 420_000
    assert get_b.json()["balances"] == {ali_b: 90_000, bilal_b: -40_000, hina_b: -50_000}


def test_whatsapp_summary_all_settled_variant(fake_db):
    client = TestClient(app)
    sample = client.post("/api/households/sample").json()
    hid = sample["household_id"]
    headers = {"Authorization": f"Bearer {sample['token']}"}
    ali, bilal, hina = [m["id"] for m in sample["members"]]
    day = sample["expenses"][0]["expense_date"]

    # Settle remaining suggested transfers: Bilal -> Ali 400, Hina -> Ali 500
    assert (
        client.post(
            f"/api/households/{hid}/repayments",
            headers=headers,
            json={"sender_id": bilal, "recipient_id": ali, "amount_paisa": 40_000, "payment_date": day},
        ).status_code
        == 201
    )
    final_res = client.post(
        f"/api/households/{hid}/repayments",
        headers=headers,
        json={"sender_id": hina, "recipient_id": ali, "amount_paisa": 50_000, "payment_date": day},
    )
    assert final_res.status_code == 201
    final_snap = final_res.json()
    assert final_snap["suggested_transfers"] == []
    assert final_snap["balances"] == {ali: 0, bilal: 0, hina: 0}
    assert "All settled — no repayments needed." in final_snap["whatsapp_summary"]
    assert "Ali: settled (PKR 0)" in final_snap["whatsapp_summary"]
    assert "#token=" not in final_snap["whatsapp_summary"]


def test_delete_household_returns_204_and_subsequent_access_404(fake_db):
    client = TestClient(app)
    sample = client.post("/api/households/sample").json()
    hid = sample["household_id"]
    token = sample["token"]

    # Bad token cannot delete -> neutral 404
    bad_del = client.delete(
        f"/api/households/{hid}",
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert bad_del.status_code == 404
    assert bad_del.json()["detail"] == "Household unavailable."
    assert hid in fake_db.households

    # Valid token deletes -> 204
    ok_del = client.delete(
        f"/api/households/{hid}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert ok_del.status_code == 204
    assert ok_del.content == b""
    assert hid not in fake_db.households

    # Subsequent reads/writes/deletes return neutral 404
    headers = {"Authorization": f"Bearer {token}"}
    r_get = client.get(f"/api/households/{hid}", headers=headers)
    assert r_get.status_code == 404
    assert r_get.json()["detail"] == "Household unavailable."

    r_del_again = client.delete(f"/api/households/{hid}", headers=headers)
    assert r_del_again.status_code == 404
    assert r_del_again.json()["detail"] == "Household unavailable."


def test_sample_household_uses_single_write_and_sets_expire_at(fake_db):
    client = TestClient(app)
    create_calls = 0
    orig_create = FakeDocRef.create

    def _counting_create(self, doc):
        nonlocal create_calls
        create_calls += 1
        return orig_create(self, doc)

    with patch.object(FakeDocRef, "create", new=_counting_create):
        sample_res = client.post("/api/households/sample")
    assert sample_res.status_code == 201
    assert create_calls == 1

    sample_id = sample_res.json()["household_id"]
    stored_sample = fake_db.households[sample_id]
    assert isinstance(stored_sample["expireAt"], datetime)
    assert stored_sample["expireAt"] > stored_sample["created_at"]

    normal_res = client.post(
        "/api/households",
        json={"name": "Normal Flat", "member_names": ["Ali", "Bilal"]},
    )
    assert normal_res.status_code == 201
    normal_id = normal_res.json()["household_id"]
    assert "expireAt" not in fake_db.households[normal_id]
