from datetime import datetime, timedelta
from fastapi.testclient import TestClient

from app.main import app
from app.services.summary import PKT_TZ


def _create_household(client: TestClient, name: str, member_names: list[str]):
    res = client.post("/api/households", json={"name": name, "member_names": member_names})
    assert res.status_code == 201
    data = res.json()
    return data["household_id"], data["token"], data["members"]


def _assert_snapshot_consistency(snap: dict) -> None:
    balances = snap["balances"]
    assert sum(balances.values()) == 0
    for member in snap["members"]:
        mid = member["id"]
        assert snap["member_breakdowns"][mid]["net_paisa"] == balances[mid]


def test_worked_example_repayment_transfers_and_void_restores_balances(fake_db):
    client = TestClient(app)
    h_id, token, members = _create_household(client, "Flat 4B", ["Ali", "Bilal", "Hina"])
    headers = {"Authorization": f"Bearer {token}"}
    ali, bilal, hina = [m["id"] for m in members]
    today_pkt = datetime.now(PKT_TZ).date().isoformat()

    # Ali pays 3,000 groceries (all 3), Bilal pays 1,200 internet (Ali, Bilal)
    assert (
        client.post(
            f"/api/households/{h_id}/expenses",
            headers=headers,
            json={
                "title": "Groceries",
                "payer_id": ali,
                "amount_paisa": 300_000,
                "expense_date": today_pkt,
                "participant_ids": [ali, bilal, hina],
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/households/{h_id}/expenses",
            headers=headers,
            json={
                "title": "Internet",
                "payer_id": bilal,
                "amount_paisa": 120_000,
                "expense_date": today_pkt,
                "participant_ids": [ali, bilal],
            },
        ).status_code
        == 201
    )

    # Hina records PKR 500 paid to Ali -> Ali +900, Bilal -400, Hina -500
    rep_res = client.post(
        f"/api/households/{h_id}/repayments",
        headers=headers,
        json={
            "sender_id": hina,
            "recipient_id": ali,
            "amount_paisa": 50_000,
            "payment_date": today_pkt,
        },
    )
    assert rep_res.status_code == 201
    snap = rep_res.json()
    assert snap["warnings"] == []
    assert snap["balances"] == {ali: 90_000, bilal: -40_000, hina: -50_000}
    assert snap["total_repayments_paisa"] == 50_000
    assert snap["suggested_transfers"] == [
        {"sender_id": bilal, "recipient_id": ali, "amount_paisa": 40_000},
        {"sender_id": hina, "recipient_id": ali, "amount_paisa": 50_000},
    ]
    _assert_snapshot_consistency(snap)

    # Verify Ali and Hina breakdown subtotals
    ali_bd = snap["member_breakdowns"][ali]
    assert (ali_bd["paid_paisa"], ali_bd["share_paisa"], ali_bd["sent_paisa"], ali_bd["received_paisa"], ali_bd["net_paisa"]) == (
        300_000,
        160_000,
        0,
        50_000,
        90_000,
    )
    hina_bd = snap["member_breakdowns"][hina]
    assert (hina_bd["paid_paisa"], hina_bd["share_paisa"], hina_bd["sent_paisa"], hina_bd["received_paisa"], hina_bd["net_paisa"]) == (
        0,
        100_000,
        50_000,
        0,
        -50_000,
    )

    rep_id = snap["repayments"][0]["id"]

    # Void restores pre-repayment balances and retains record in Firestore
    void_res = client.post(f"/api/households/{h_id}/repayments/{rep_id}/void", headers=headers)
    assert void_res.status_code == 200
    void_snap = void_res.json()
    assert void_snap["balances"] == {ali: 140_000, bilal: -40_000, hina: -100_000}
    assert void_snap["repayments"] == []
    assert void_snap["total_repayments_paisa"] == 0
    _assert_snapshot_consistency(void_snap)

    stored_doc = fake_db.collection("households").document(h_id).get().to_dict()
    assert len(stored_doc["repayments"]) == 1
    assert stored_doc["repayments"][0]["voided_at"] is not None

    # Voiding again or unknown ID -> neutral 404
    assert client.post(f"/api/households/{h_id}/repayments/{rep_id}/void", headers=headers).status_code == 404
    assert client.post(f"/api/households/{h_id}/repayments/missing1/void", headers=headers).status_code == 404


def test_overpayment_and_out_of_order_repayments_accepted_with_warnings(fake_db):
    client = TestClient(app)
    h_id, token, members = _create_household(client, "Flat 4B", ["Ali", "Bilal", "Hina"])
    headers = {"Authorization": f"Bearer {token}"}
    ali, bilal, hina = [m["id"] for m in members]
    today_pkt = datetime.now(PKT_TZ).date().isoformat()

    # Ali pays 3,000 shared by all 3 (+2000, -1000, -1000)
    client.post(
        f"/api/households/{h_id}/expenses",
        headers=headers,
        json={
            "title": "Groceries",
            "payer_id": ali,
            "amount_paisa": 300_000,
            "expense_date": today_pkt,
            "participant_ids": [ali, bilal, hina],
        },
    )

    # Bilal repays Hina PKR 200 when Hina is a debtor ("out of order") -> accepted with warning
    res_ooo = client.post(
        f"/api/households/{h_id}/repayments",
        headers=headers,
        json={
            "sender_id": bilal,
            "recipient_id": hina,
            "amount_paisa": 20_000,
            "payment_date": today_pkt,
        },
    )
    assert res_ooo.status_code == 201
    snap_ooo = res_ooo.json()
    assert len(snap_ooo["warnings"]) >= 1
    assert snap_ooo["balances"] == {ali: 200_000, bilal: -80_000, hina: -120_000}
    _assert_snapshot_consistency(snap_ooo)

    # Hina overpays Ali PKR 1,500 when Hina owes PKR 1,200 -> accepted with warning
    res_over = client.post(
        f"/api/households/{h_id}/repayments",
        headers=headers,
        json={
            "sender_id": hina,
            "recipient_id": ali,
            "amount_paisa": 150_000,
            "payment_date": today_pkt,
        },
    )
    assert res_over.status_code == 201
    snap_over = res_over.json()
    assert any("exceeds" in w.lower() for w in snap_over["warnings"])
    assert snap_over["balances"] == {ali: 50_000, bilal: -80_000, hina: 30_000}
    _assert_snapshot_consistency(snap_over)


def test_deleting_expense_keeps_repayments_and_archived_member_repayment(fake_db):
    client = TestClient(app)
    h_id, token, members = _create_household(client, "Hostel Room", ["Ali", "Bilal"])
    headers = {"Authorization": f"Bearer {token}"}
    ali, bilal = [m["id"] for m in members]
    today_pkt = datetime.now(PKT_TZ).date().isoformat()

    exp_res = client.post(
        f"/api/households/{h_id}/expenses",
        headers=headers,
        json={
            "title": "Tea",
            "payer_id": ali,
            "amount_paisa": 10_000,
            "expense_date": today_pkt,
            "participant_ids": [ali, bilal],
        },
    )
    assert exp_res.status_code == 201
    exp_id = exp_res.json()["expenses"][0]["id"]

    # Bilal pays Ali PKR 50
    rep_res = client.post(
        f"/api/households/{h_id}/repayments",
        headers=headers,
        json={
            "sender_id": bilal,
            "recipient_id": ali,
            "amount_paisa": 5_000,
            "payment_date": today_pkt,
        },
    )
    assert rep_res.status_code == 201
    rep_id = rep_res.json()["repayments"][0]["id"]
    assert rep_res.json()["balances"] == {ali: 0, bilal: 0}

    # Deleting the expense keeps the repayment: Ali now owes Bilal PKR 50
    del_res = client.delete(f"/api/households/{h_id}/expenses/{exp_id}", headers=headers)
    assert del_res.status_code == 200
    del_snap = del_res.json()
    assert del_snap["balances"] == {ali: -5_000, bilal: 5_000}
    assert len(del_snap["repayments"]) == 1
    _assert_snapshot_consistency(del_snap)

    # Voiding repayment restores all zero
    void_res = client.post(f"/api/households/{h_id}/repayments/{rep_id}/void", headers=headers)
    assert void_res.status_code == 200
    assert void_res.json()["balances"] == {ali: 0, bilal: 0}
    _assert_snapshot_consistency(void_res.json())

    # Archived member still allowed to settle in repayment
    client.patch(f"/api/households/{h_id}/members/{bilal}", headers=headers, json={"archived": True})
    arch_rep = client.post(
        f"/api/households/{h_id}/repayments",
        headers=headers,
        json={
            "sender_id": bilal,
            "recipient_id": ali,
            "amount_paisa": 1_000,
            "payment_date": today_pkt,
        },
    )
    assert arch_rep.status_code == 201
    assert arch_rep.json()["balances"] == {ali: -1_000, bilal: 1_000}
    _assert_snapshot_consistency(arch_rep.json())


def test_cross_household_ids_neutral_404_cap_200_and_422_validation(fake_db):
    client = TestClient(app)
    h_a, tok_a, mem_a = _create_household(client, "Household A", ["Ali", "Bilal"])
    _, _, mem_b = _create_household(client, "Household B", ["Zara", "Omar"])
    headers_a = {"Authorization": f"Bearer {tok_a}"}
    ali, bilal = mem_a[0]["id"], mem_a[1]["id"]
    zara_b = mem_b[0]["id"]
    today_pkt = datetime.now(PKT_TZ).date().isoformat()
    tomorrow_pkt = (datetime.now(PKT_TZ).date() + timedelta(days=1)).isoformat()

    # Bad token -> neutral 404
    bad_res = client.post(
        f"/api/households/{h_a}/repayments",
        headers={"Authorization": "Bearer wrong-token"},
        json={
            "sender_id": bilal,
            "recipient_id": ali,
            "amount_paisa": 100,
            "payment_date": today_pkt,
        },
    )
    assert bad_res.status_code == 404
    assert bad_res.json()["detail"] == "Household unavailable."

    # Cross-household member ID -> 422
    cross_res = client.post(
        f"/api/households/{h_a}/repayments",
        headers=headers_a,
        json={
            "sender_id": zara_b,
            "recipient_id": ali,
            "amount_paisa": 100,
            "payment_date": today_pkt,
        },
    )
    assert cross_res.status_code == 422

    # 422 validation cases
    invalid_payloads = [
        # Same sender and recipient
        {"sender_id": ali, "recipient_id": ali, "amount_paisa": 100, "payment_date": today_pkt},
        # Zero and negative amount
        {"sender_id": ali, "recipient_id": bilal, "amount_paisa": 0, "payment_date": today_pkt},
        {"sender_id": ali, "recipient_id": bilal, "amount_paisa": -50, "payment_date": today_pkt},
        # Exceeds 100_000_000 paisa cap
        {"sender_id": ali, "recipient_id": bilal, "amount_paisa": 100_000_001, "payment_date": today_pkt},
        # Float amount rejected by StrictInt
        {"sender_id": ali, "recipient_id": bilal, "amount_paisa": 10.5, "payment_date": today_pkt},
        # Date out of bounds
        {"sender_id": ali, "recipient_id": bilal, "amount_paisa": 100, "payment_date": "2019-12-31"},
        {"sender_id": ali, "recipient_id": bilal, "amount_paisa": 100, "payment_date": tomorrow_pkt},
        # Blank sender
        {"sender_id": "   ", "recipient_id": bilal, "amount_paisa": 100, "payment_date": today_pkt},
    ]
    for bad in invalid_payloads:
        res = client.post(f"/api/households/{h_a}/repayments", headers=headers_a, json=bad)
        assert res.status_code == 422, f"Expected 422 for {bad}, got {res.status_code}: {res.text}"

    # Pre-populate 199 retained repayments (including voided) -> 200th succeeds, 201st fails 409
    existing = fake_db.households[h_a]
    existing["repayments"] = [
        {
            "id": f"r{i:03d}",
            "sender_id": bilal,
            "recipient_id": ali,
            "amount_paisa": 100,
            "payment_date": today_pkt,
            "created_at": existing["created_at"],
            "voided_at": existing["created_at"] if i % 2 == 0 else None,
        }
        for i in range(199)
    ]

    res_200 = client.post(
        f"/api/households/{h_a}/repayments",
        headers=headers_a,
        json={
            "sender_id": bilal,
            "recipient_id": ali,
            "amount_paisa": 100,
            "payment_date": today_pkt,
        },
    )
    assert res_200.status_code == 201
    _assert_snapshot_consistency(res_200.json())

    res_201 = client.post(
        f"/api/households/{h_a}/repayments",
        headers=headers_a,
        json={
            "sender_id": bilal,
            "recipient_id": ali,
            "amount_paisa": 100,
            "payment_date": today_pkt,
        },
    )
    assert res_201.status_code == 409
