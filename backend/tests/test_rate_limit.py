from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.security.rate_limit import (
    RATE_LIMIT_MAX_REQUESTS,
    SlidingWindowRateLimiter,
    extract_client_ip,
)


def test_extract_client_ip_uses_rightmost_valid_xff_and_falls_back():
    req_xff = SimpleNamespace(
        headers={"x-forwarded-for": "198.51.100.1, bogus, 203.0.113.42"},
        client=SimpleNamespace(host="10.0.0.1"),
    )
    assert extract_client_ip(req_xff) == "203.0.113.42"

    req_spoof = SimpleNamespace(
        headers={"x-forwarded-for": "not-an-ip"},
        client=SimpleNamespace(host="127.0.0.1"),
    )
    assert extract_client_ip(req_spoof) == "127.0.0.1"


def test_sliding_window_rate_limiter_allows_and_recovers():
    now = [100.0]
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60.0, clock=lambda: now[0])

    assert limiter.check("203.0.113.5") == (True, 0)
    now[0] = 110.0
    assert limiter.check("203.0.113.5") == (True, 0)

    allowed, retry_after = limiter.check("203.0.113.5")
    assert allowed is False
    assert retry_after == 50

    now[0] = 160.1
    assert limiter.check("203.0.113.5") == (True, 0)


def test_creation_endpoints_return_429_when_rate_limit_exceeded(fake_db):
    client = TestClient(app)
    headers_ip1 = {"X-Forwarded-For": "198.51.100.10, 203.0.113.99"}

    for idx in range(RATE_LIMIT_MAX_REQUESTS):
        if idx % 2 == 0:
            res = client.post("/api/households/sample", headers=headers_ip1)
        else:
            res = client.post(
                "/api/households",
                headers=headers_ip1,
                json={"name": f"Flat {idx}", "member_names": ["Ali", "Bilal"]},
            )
        assert res.status_code == 201

    limited = client.post("/api/households/sample", headers=headers_ip1)
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) >= 1
    assert "wait a minute" in limited.json()["detail"].lower()

    # Spoofing a different leftmost X-Forwarded-For entry with the same Cloud Run IP is still blocked
    spoofed_left = client.post(
        "/api/households",
        headers={"X-Forwarded-For": "192.0.2.77, 203.0.113.99"},
        json={"name": "Spoof", "member_names": ["Ali", "Bilal"]},
    )
    assert spoofed_left.status_code == 429

    # A different client IP is unaffected
    other_ip = client.post(
        "/api/households/sample",
        headers={"X-Forwarded-For": "203.0.113.100"},
    )
    assert other_ip.status_code == 201
