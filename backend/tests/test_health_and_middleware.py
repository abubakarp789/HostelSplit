from fastapi.testclient import TestClient
from google.api_core.exceptions import ServiceUnavailable

from app.main import MAX_MUTATION_BYTES, app


def test_health_ok_and_cache_headers(fake_db):
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}
    assert res.headers["Cache-Control"] == "no-store"
    assert res.headers["Referrer-Policy"] == "no-referrer"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert fake_db.last_collection == "households"
    assert fake_db.last_doc_id == "healthcheck-probe"


def test_health_503_when_firestore_unreachable(fake_db):
    fake_db.health_error = ServiceUnavailable("Firestore down")
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 503
    assert res.json() == {"detail": "Service temporarily unavailable."}
    assert res.headers["Cache-Control"] == "no-store"
    assert res.headers["Referrer-Policy"] == "no-referrer"
    assert res.headers["X-Frame-Options"] == "DENY"


def test_middleware_16kb_limit_and_security_headers(fake_db):
    client = TestClient(app)

    oversized_payload = '{"name":"' + ("x" * (MAX_MUTATION_BYTES + 100)) + '"}'
    too_big = client.post(
        "/api/households",
        content=oversized_payload,
        headers={"Content-Type": "application/json"},
    )
    assert too_big.status_code == 422
    assert too_big.json() == {"detail": "Request payload too large."}
    assert too_big.headers["Cache-Control"] == "no-store"
    assert too_big.headers["Referrer-Policy"] == "no-referrer"
    assert too_big.headers["X-Frame-Options"] == "DENY"

    ok_create = client.post(
        "/api/households",
        json={"name": "Flat 4B", "member_names": ["Ali", "Bilal"]},
    )
    assert ok_create.status_code == 201
    assert ok_create.headers["Cache-Control"] == "no-store"
    assert ok_create.headers["Referrer-Policy"] == "no-referrer"
    assert ok_create.headers["X-Frame-Options"] == "DENY"

    root = client.get("/")
    assert root.headers["Referrer-Policy"] == "no-referrer"
    assert root.headers["X-Frame-Options"] == "DENY"
