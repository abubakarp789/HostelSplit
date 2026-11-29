from unittest.mock import patch

from fastapi import Request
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


def test_health_shallow_skips_firestore(fake_db):
    fake_db.health_error = ServiceUnavailable("Firestore down")
    client = TestClient(app)
    res = client.get("/api/health?check_db=false")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}
    assert res.headers["Cache-Control"] == "no-store"
    assert fake_db.last_doc_id is None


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


def test_middleware_rejects_oversized_content_length_before_reading_body(fake_db):
    client = TestClient(app)

    async def _forbid_stream(self):
        raise AssertionError("Body stream should not be read when Content-Length exceeds limit.")
        yield b""  # pragma: no cover

    with patch.object(Request, "stream", new=_forbid_stream):
        res = client.post(
            "/api/households",
            content=b'{"name":"ok","member_names":["A","B"]}',
            headers={
                "Content-Type": "application/json",
                "Content-Length": str(MAX_MUTATION_BYTES + 1),
            },
        )
    assert res.status_code == 422
    assert res.json() == {"detail": "Request payload too large."}
    assert res.headers["Cache-Control"] == "no-store"


def test_middleware_enforces_limit_on_streamed_body_without_content_length(fake_db):
    client = TestClient(app)

    def _oversized_chunks():
        yield b'{"name":"'
        yield b"a" * (MAX_MUTATION_BYTES // 2)
        yield b"b" * (MAX_MUTATION_BYTES // 2 + 100)
        yield b'","member_names":["Ali","Bilal"]}'

    too_big = client.post(
        "/api/households",
        content=_oversized_chunks(),
        headers={"Content-Type": "application/json"},
    )
    assert too_big.status_code == 422
    assert too_big.json() == {"detail": "Request payload too large."}

    def _small_chunks():
        yield b'{"name":"Streamed Flat",'
        yield b'"member_names":["Ali","Bilal"]}'

    ok_stream = client.post(
        "/api/households",
        content=_small_chunks(),
        headers={"Content-Type": "application/json"},
    )
    assert ok_stream.status_code == 201
    assert ok_stream.json()["name"] == "Streamed Flat"
