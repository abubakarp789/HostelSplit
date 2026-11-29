from copy import deepcopy
from unittest.mock import patch

import pytest

import app.db.firestore_client as fc
from app.security.rate_limit import creation_rate_limiter


class FakeSnapshot:
    """Minimal Firestore DocumentSnapshot double."""

    def __init__(self, doc_id: str, data: dict | None):
        self.id = doc_id
        self._data = deepcopy(data) if data is not None else None
        self.exists = self._data is not None

    def to_dict(self) -> dict | None:
        return deepcopy(self._data) if self._data is not None else None


class FakeTransaction:
    """Minimal Firestore Transaction double recording atomic updates and deletes."""

    def __init__(self):
        self._updates: list[tuple[FakeDocRef, dict]] = []
        self._deletes: list[FakeDocRef] = []

    def update(self, doc_ref: "FakeDocRef", fields: dict) -> None:
        self._updates.append((doc_ref, deepcopy(fields)))

    def delete(self, doc_ref: "FakeDocRef") -> None:
        self._deletes.append(doc_ref)

    def commit(self) -> None:
        for doc_ref, fields in self._updates:
            doc_ref._store[doc_ref._id].update(fields)
        for doc_ref in self._deletes:
            doc_ref._store.pop(doc_ref._id, None)


class FakeDocRef:
    """Minimal Firestore DocumentReference double."""

    def __init__(self, store: dict, doc_id: str):
        self._store = store
        self._id = doc_id

    def create(self, doc: dict) -> None:
        self._store[self._id] = deepcopy(doc)

    def get(self, transaction=None) -> FakeSnapshot:
        return FakeSnapshot(self._id, self._store.get(self._id))


class FakeCollection:
    """Minimal Firestore CollectionReference double."""

    def __init__(self, store: dict):
        self._store = store

    def document(self, doc_id: str) -> FakeDocRef:
        return FakeDocRef(self._store, doc_id)


class FakeFirestoreDB:
    """In-memory Firestore client double supporting @firestore.transactional."""

    def __init__(self):
        self.households: dict[str, dict] = {}
        self.last_collection: str | None = None
        self.last_doc_id: str | None = None
        self.health_error: Exception | None = None

    def collection(self, name: str) -> FakeCollection:
        self.last_collection = name
        if name == "households":
            outer = self

            class _TrackingCollection(FakeCollection):
                def document(self, doc_id: str) -> FakeDocRef:
                    outer.last_doc_id = doc_id
                    ref = super().document(doc_id)
                    if doc_id == "healthcheck-probe" and outer.health_error is not None:
                        err = outer.health_error

                        def _fail_get(transaction=None):
                            raise err

                        ref.get = _fail_get  # type: ignore[method-assign]
                    return ref

            return _TrackingCollection(self.households)
        raise AssertionError(f"Unexpected collection: {name}")

    def transaction(self) -> FakeTransaction:
        return FakeTransaction()


@pytest.fixture
def fake_db():
    """Patch Firestore client and transactional decorator to use an in-memory DB."""
    creation_rate_limiter.reset()
    db = FakeFirestoreDB()

    def _fake_transactional(fn):
        def _wrapper(transaction, *args, **kwargs):
            result = fn(transaction, *args, **kwargs)
            transaction.commit()
            return result

        return _wrapper

    with (
        patch.object(fc, "get_firestore_client", return_value=db),
        patch.object(fc.firestore, "transactional", side_effect=_fake_transactional),
    ):
        yield db
