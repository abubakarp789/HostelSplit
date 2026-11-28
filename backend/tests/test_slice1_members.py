from copy import deepcopy
from unittest.mock import patch

from fastapi.testclient import TestClient

import app.db.firestore_client as fc
from app.main import app


class _FakeSnapshot:
    """Minimal Firestore DocumentSnapshot double."""

    def __init__(self, doc_id: str, data: dict | None):
        self.id = doc_id
        self._data = deepcopy(data) if data is not None else None
        self.exists = self._data is not None

    def to_dict(self) -> dict | None:
        return deepcopy(self._data) if self._data is not None else None


class _FakeTransaction:
    """Minimal Firestore Transaction double recording atomic updates."""

    def __init__(self):
        self._updates: list[tuple[dict, dict]] = []

    def update(self, doc_ref, fields: dict) -> None:
        self._updates.append((doc_ref, deepcopy(fields)))

    def commit(self) -> None:
        for doc_ref, fields in self._updates:
            doc_ref._store[doc_ref._id].update(fields)


class _FakeDocRef:
    """Minimal Firestore DocumentReference double."""

    def __init__(self, store: dict, doc_id: str):
        self._store = store
        self._id = doc_id

    def create(self, doc: dict) -> None:
        self._store[self._id] = deepcopy(doc)

    def get(self, transaction=None) -> _FakeSnapshot:
        return _FakeSnapshot(self._id, self._store.get(self._id))


class _FakeCollection:
    def __init__(self, store: dict):
        self._store = store

    def document(self, doc_id: str) -> _FakeDocRef:
        return _FakeDocRef(self._store, doc_id)


class _FakeFirestoreDB:
    """In-memory Firestore client double supporting @firestore.transactional."""

    def __init__(self):
        self.households: dict[str, dict] = {}

    def collection(self, name: str) -> _FakeCollection:
        assert name == "households"
        return _FakeCollection(self.households)

    def transaction(self) -> _FakeTransaction:
        return _FakeTransaction()


def _patch_firestore(fake_db: _FakeFirestoreDB):
    """Patch get_firestore_client and firestore.transactional to run against fake_db."""
    def _fake_transactional(fn):
        def _wrapper(transaction, *args, **kwargs):
            result = fn(transaction, *args, **kwargs)
            transaction.commit()
            return result
        return _wrapper

    return (
        patch.object(fc, "get_firestore_client", return_value=fake_db),
        patch.object(fc.firestore, "transactional", side_effect=_fake_transactional),
    )


def test_get_household_and_neutral_404():
    fake_db = _FakeFirestoreDB()
    p1, p2 = _patch_firestore(fake_db)
    with p1, p2:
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


def test_add_rename_archive_members_caps_and_duplicates():
    fake_db = _FakeFirestoreDB()
    p1, p2 = _patch_firestore(fake_db)
    with p1, p2:
        client = TestClient(app)
        created = client.post(
            "/api/households",
            json={"name": "Hostel 2", "member_names": ["Ali", "Bilal"]},
        ).json()
        h_id = created["household_id"]
        headers = {"Authorization": f"Bearer {created['token']}"}

        # Duplicate name rejected (case-insensitive)
        dup = client.post(f"/api/households/{h_id}/members", json={"display_name": "  ali "}, headers=headers)
        assert dup.status_code == 409

        # Add 6 more to hit the 8-member cap
        for name in ["Hina", "Sana", "Hamza", "Zain", "Omar", "Ayesha"]:
            res = client.post(f"/api/households/{h_id}/members", json={"display_name": name}, headers=headers)
            assert res.status_code == 201

        # 9th member blocked
        over_cap = client.post(f"/api/households/{h_id}/members", json={"display_name": "Ninth"}, headers=headers)
        assert over_cap.status_code == 409

        members = client.get(f"/api/households/{h_id}", headers=headers).json()["members"]
        assert len(members) == 8
        assert [m["join_order"] for m in members] == list(range(1, 9))

        bilal = members[1]
        # Rename Bilal -> Bilal K
        renamed = client.patch(
            f"/api/households/{h_id}/members/{bilal['id']}",
            json={"display_name": "Bilal K"},
            headers=headers,
        )
        assert renamed.status_code == 200
        assert renamed.json()["members"][1]["display_name"] == "Bilal K"

        # Rename collision blocked
        collide = client.patch(
            f"/api/households/{h_id}/members/{bilal['id']}",
            json={"display_name": "ALI"},
            headers=headers,
        )
        assert collide.status_code == 409

        # Archive Bilal K
        archived = client.patch(
            f"/api/households/{h_id}/members/{bilal['id']}",
            json={"archived": True},
            headers=headers,
        )
        assert archived.status_code == 200
        assert archived.json()["members"][1]["archived_at"] is not None

        # Unknown member returns 404
        missing_member = client.patch(
            f"/api/households/{h_id}/members/nonexistent",
            json={"archived": True},
            headers=headers,
        )
        assert missing_member.status_code == 404
