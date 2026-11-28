from datetime import datetime, timedelta
from fastapi.testclient import TestClient

from app.main import app
from app.services.summary import PKT_TZ


def _create_household(client: TestClient, name: str, member_names: list[str]):
    res = client.post("/api/households", json={"name": name, "member_names": member_names})
    assert res.status_code == 201
    data = res.json()
    return data["household_id"], data["token"], data["members"]


def test_expenses_happy_path_create_edit_soft_delete(fake_db):
    client = TestClient(app)
    h_id, token, members = _create_household(client, "Flat 4B", ["Ali", "Bilal", "Hina"])
    headers = {"Authorization": f"Bearer {token}"}
    ali, bilal, hina = [m["id"] for m in members]
    today_pkt = datetime.now(PKT_TZ).date().isoformat()

    # Add Ali PKR 3,000 groceries shared by all 3
    res1 = client.post(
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
    assert res1.status_code == 201
    snap1 = res1.json()
    assert snap1["balances"] == {ali: 200_000, bilal: -100_000, hina: -100_000}

    # Add Bilal PKR 1,200 internet shared by Ali & Bilal only
    res2 = client.post(
        f"/api/households/{h_id}/expenses",
        headers=headers,
        json={
            "title": "Internet",
            "payer_id": bilal,
            "amount_paisa": 120_000,
            "expense_date": today_pkt,
            "participant_ids": [ali, bilal],
        },
    )
    assert res2.status_code == 201
    snap2 = res2.json()
    assert snap2["balances"] == {ali: 140_000, bilal: -40_000, hina: -100_000}
    assert len(snap2["expenses"]) == 2
    internet_id = snap2["expenses"][1]["id"] if snap2["expenses"][1]["title"] == "Internet" else snap2["expenses"][0]["id"]

    # Edit Internet to PKR 100 among all 3 -> check remainder shares & updated balances
    res_edit = client.patch(
        f"/api/households/{h_id}/expenses/{internet_id}",
        headers=headers,
        json={
            "title": "Internet Updated",
            "payer_id": bilal,
            "amount_paisa": 10_000,
            "expense_date": today_pkt,
            "participant_ids": [hina, ali, bilal],
        },
    )
    assert res_edit.status_code == 200
    edited_exp = next(e for e in res_edit.json()["expenses"] if e["id"] == internet_id)
    assert edited_exp["shares"] == [
        {"member_id": ali, "share_paisa": 3_334},
        {"member_id": bilal, "share_paisa": 3_333},
        {"member_id": hina, "share_paisa": 3_333},
    ]

    # Soft delete Internet Updated -> balances return to groceries-only
    res_del = client.delete(f"/api/households/{h_id}/expenses/{internet_id}", headers=headers)
    assert res_del.status_code == 200
    snap_del = res_del.json()
    assert len(snap_del["expenses"]) == 1
    assert snap_del["balances"] == {ali: 200_000, bilal: -100_000, hina: -100_000}

    # Deleting again or patching soft-deleted returns 404
    assert client.delete(f"/api/households/{h_id}/expenses/{internet_id}", headers=headers).status_code == 404
    assert (
        client.patch(
            f"/api/households/{h_id}/expenses/{internet_id}",
            headers=headers,
            json={
                "title": "X",
                "payer_id": bilal,
                "amount_paisa": 1_000,
                "expense_date": today_pkt,
                "participant_ids": [ali],
            },
        ).status_code
        == 404
    )


def test_cross_household_member_rejected_and_neutral_404_on_bad_token(fake_db):
    client = TestClient(app)
    h_a, tok_a, mem_a = _create_household(client, "Household A", ["Ali", "Bilal"])
    _, _, mem_b = _create_household(client, "Household B", ["Sana", "Zain"])
    headers_a = {"Authorization": f"Bearer {tok_a}"}
    ali_a = mem_a[0]["id"]
    sana_b = mem_b[0]["id"]
    today_pkt = datetime.now(PKT_TZ).date().isoformat()

    # Cross-household payer rejected (422)
    bad_payer = client.post(
        f"/api/households/{h_a}/expenses",
        headers=headers_a,
        json={
            "title": "Cross payer",
            "payer_id": sana_b,
            "amount_paisa": 5_000,
            "expense_date": today_pkt,
            "participant_ids": [ali_a],
        },
    )
    assert bad_payer.status_code == 422

    # Cross-household participant rejected (422)
    bad_part = client.post(
        f"/api/households/{h_a}/expenses",
        headers=headers_a,
        json={
            "title": "Cross participant",
            "payer_id": ali_a,
            "amount_paisa": 5_000,
            "expense_date": today_pkt,
            "participant_ids": [ali_a, sana_b],
        },
    )
    assert bad_part.status_code == 422

    # Neutral 404 on bad token
    bad_auth = client.post(
        f"/api/households/{h_a}/expenses",
        headers={"Authorization": "Bearer wrong-token"},
        json={
            "title": "Unauthorized",
            "payer_id": ali_a,
            "amount_paisa": 5_000,
            "expense_date": today_pkt,
            "participant_ids": [ali_a],
        },
    )
    assert bad_auth.status_code == 404
    assert bad_auth.json() == {"detail": "Household unavailable."}


def test_archived_member_rules_on_create_and_edit(fake_db):
    client = TestClient(app)
    h_id, tok, members = _create_household(client, "Hostel", ["Ali", "Bilal", "Hina"])
    headers = {"Authorization": f"Bearer {tok}"}
    ali, bilal, hina = [m["id"] for m in members]
    today_pkt = datetime.now(PKT_TZ).date().isoformat()

    # Create expense with Bilal as participant and Hina as payer
    exp_res = client.post(
        f"/api/households/{h_id}/expenses",
        headers=headers,
        json={
            "title": "Gas",
            "payer_id": ali,
            "amount_paisa": 20_000,
            "expense_date": today_pkt,
            "participant_ids": [ali, bilal],
        },
    )
    assert exp_res.status_code == 201
    exp_id = exp_res.json()["expenses"][0]["id"]

    # Archive Bilal and Hina
    assert client.patch(f"/api/households/{h_id}/members/{bilal}", headers=headers, json={"archived": True}).status_code == 200
    assert client.patch(f"/api/households/{h_id}/members/{hina}", headers=headers, json={"archived": True}).status_code == 200

    # Archived member cannot be added to NEW expense
    assert (
        client.post(
            f"/api/households/{h_id}/expenses",
            headers=headers,
            json={
                "title": "New Water",
                "payer_id": ali,
                "amount_paisa": 10_000,
                "expense_date": today_pkt,
                "participant_ids": [ali, bilal],
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/households/{h_id}/expenses",
            headers=headers,
            json={
                "title": "New Water",
                "payer_id": bilal,
                "amount_paisa": 10_000,
                "expense_date": today_pkt,
                "participant_ids": [ali],
            },
        ).status_code
        == 422
    )

    # Editing old expense retains already-referenced archived Bilal
    retain_res = client.patch(
        f"/api/households/{h_id}/expenses/{exp_id}",
        headers=headers,
        json={
            "title": "Gas Adjusted",
            "payer_id": ali,
            "amount_paisa": 30_000,
            "expense_date": today_pkt,
            "participant_ids": [ali, bilal],
        },
    )
    assert retain_res.status_code == 200
    assert retain_res.json()["balances"][bilal] == -15_000

    # Editing old expense CANNOT introduce newly archived Hina
    reject_new_arch = client.patch(
        f"/api/households/{h_id}/expenses/{exp_id}",
        headers=headers,
        json={
            "title": "Gas Adjusted",
            "payer_id": ali,
            "amount_paisa": 30_000,
            "expense_date": today_pkt,
            "participant_ids": [ali, bilal, hina],
        },
    )
    assert reject_new_arch.status_code == 422


def test_cap_200_retained_expenses_and_422_validation_cases(fake_db):
    client = TestClient(app)
    h_id, tok, members = _create_household(client, "Big Cap", ["Ali", "Bilal"])
    headers = {"Authorization": f"Bearer {tok}"}
    ali, bilal = [m["id"] for m in members]
    today_pkt = datetime.now(PKT_TZ).date().isoformat()
    tomorrow_pkt = (datetime.now(PKT_TZ).date() + timedelta(days=1)).isoformat()

    # 422 cases
    invalid_bodies = [
        {"title": "   ", "payer_id": ali, "amount_paisa": 100, "expense_date": today_pkt, "participant_ids": [ali]},
        {"title": "a" * 101, "payer_id": ali, "amount_paisa": 100, "expense_date": today_pkt, "participant_ids": [ali]},
        {"title": "Zero", "payer_id": ali, "amount_paisa": 0, "expense_date": today_pkt, "participant_ids": [ali]},
        {"title": "Neg", "payer_id": ali, "amount_paisa": -10, "expense_date": today_pkt, "participant_ids": [ali]},
        {"title": "Float", "payer_id": ali, "amount_paisa": 12.5, "expense_date": today_pkt, "participant_ids": [ali]},
        {"title": "OverCap", "payer_id": ali, "amount_paisa": 100_000_001, "expense_date": today_pkt, "participant_ids": [ali]},
        {"title": "OldDate", "payer_id": ali, "amount_paisa": 100, "expense_date": "2019-12-31", "participant_ids": [ali]},
        {"title": "FutureDate", "payer_id": ali, "amount_paisa": 100, "expense_date": tomorrow_pkt, "participant_ids": [ali]},
        {"title": "NoParts", "payer_id": ali, "amount_paisa": 100, "expense_date": today_pkt, "participant_ids": []},
        {"title": "DupParts", "payer_id": ali, "amount_paisa": 100, "expense_date": today_pkt, "participant_ids": [ali, ali]},
    ]
    for body in invalid_bodies:
        r = client.post(f"/api/households/{h_id}/expenses", headers=headers, json=body)
        assert r.status_code == 422, f"Expected 422 for {body}"

    # Pre-seed 199 expenses (including 1 soft-deleted) in fake_db to test 200 cap cleanly
    base_exp = client.post(
        f"/api/households/{h_id}/expenses",
        headers=headers,
        json={"title": "Seed", "payer_id": ali, "amount_paisa": 200, "expense_date": today_pkt, "participant_ids": [ali, bilal]},
    )
    assert base_exp.status_code == 201
    doc = fake_db.households[h_id]
    first_exp = dict(doc["expenses"][0])
    for i in range(1, 199):
        doc["expenses"].append({**first_exp, "id": f"e{i:06d}", "deleted_at": "2026-11-29T00:00:00+00:00" if i == 1 else None})

    # 200th succeeds
    r_200 = client.post(
        f"/api/households/{h_id}/expenses",
        headers=headers,
        json={"title": "200th", "payer_id": ali, "amount_paisa": 200, "expense_date": today_pkt, "participant_ids": [ali, bilal]},
    )
    assert r_200.status_code == 201

    # 201st blocked with 409 (retained count includes soft-deleted)
    r_201 = client.post(
        f"/api/households/{h_id}/expenses",
        headers=headers,
        json={"title": "201st", "payer_id": ali, "amount_paisa": 200, "expense_date": today_pkt, "participant_ids": [ali, bilal]},
    )
    assert r_201.status_code == 409
