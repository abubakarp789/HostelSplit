from fastapi.testclient import TestClient

from app.main import app


def test_get_household_and_neutral_404(fake_db):
    client = TestClient(app)
    created = client.post(
        "/api/households",
        json={"name": "Flat 4B", "member_names": ["Ali", "Bilal"]},
    )
    assert created.status_code == 201
    h_id = created.json()["household_id"]
    token = created.json()["token"]

    ok = client.get(f"/api/households/{h_id}", headers={"Authorization": f"Bearer {token}"})
    assert ok.status_code == 200
    assert ok.json()["name"] == "Flat 4B"
    assert [m["display_name"] for m in ok.json()["members"]] == ["Ali", "Bilal"]

    missing_header = client.get(f"/api/households/{h_id}")
    wrong_token = client.get(f"/api/households/{h_id}", headers={"Authorization": "Bearer wrong"})
    unknown_id = client.get("/api/households/doesnotexist", headers={"Authorization": f"Bearer {token}"})
    assert missing_header.status_code == 404
    assert wrong_token.status_code == 404
    assert unknown_id.status_code == 404
    assert missing_header.json() == wrong_token.json() == unknown_id.json()


def test_add_rename_archive_members_caps_and_duplicates(fake_db):
    client = TestClient(app)
    created = client.post(
        "/api/households",
        json={"name": "Hostel 2", "member_names": ["Ali", "Bilal"]},
    ).json()
    h_id = created["household_id"]
    headers = {"Authorization": f"Bearer {created['token']}"}

    dup = client.post(f"/api/households/{h_id}/members", json={"display_name": "  ali "}, headers=headers)
    assert dup.status_code == 409

    for name in ["Hina", "Sana", "Hamza", "Zain", "Omar", "Ayesha"]:
        res = client.post(f"/api/households/{h_id}/members", json={"display_name": name}, headers=headers)
        assert res.status_code == 201

    over_cap = client.post(f"/api/households/{h_id}/members", json={"display_name": "Ninth"}, headers=headers)
    assert over_cap.status_code == 409

    members = client.get(f"/api/households/{h_id}", headers=headers).json()["members"]
    assert len(members) == 8
    assert [m["join_order"] for m in members] == list(range(1, 9))

    bilal = members[1]
    renamed = client.patch(
        f"/api/households/{h_id}/members/{bilal['id']}",
        json={"display_name": "Bilal K"},
        headers=headers,
    )
    assert renamed.status_code == 200
    assert renamed.json()["members"][1]["display_name"] == "Bilal K"

    collide = client.patch(
        f"/api/households/{h_id}/members/{bilal['id']}",
        json={"display_name": "ALI"},
        headers=headers,
    )
    assert collide.status_code == 409

    archived = client.patch(
        f"/api/households/{h_id}/members/{bilal['id']}",
        json={"archived": True},
        headers=headers,
    )
    assert archived.status_code == 200
    assert archived.json()["members"][1]["archived_at"] is not None

    missing_member = client.patch(
        f"/api/households/{h_id}/members/nonexistent",
        json={"archived": True},
        headers=headers,
    )
    assert missing_member.status_code == 404
