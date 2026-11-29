from collections import deque
import ipaddress
import math
from threading import Lock
import time
from typing import Callable

from fastapi import HTTPException, Request

RATE_LIMIT_MAX_REQUESTS = 10
RATE_LIMIT_WINDOW_SECONDS = 60.0


def extract_client_ip(request: Request) -> str:
    """Resolve client IP safely for Cloud Run using the rightmost valid X-Forwarded-For IP."""
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        for raw_part in reversed(xff.split(",")):
            candidate = raw_part.strip()
            if not candidate:
                continue
            try:
                return str(ipaddress.ip_address(candidate))
            except ValueError:
                continue
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-IP sliding-window rate limiter."""

    def __init__(
        self,
        max_requests: int = RATE_LIMIT_MAX_REQUESTS,
        window_seconds: float = RATE_LIMIT_WINDOW_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check(self, key: str) -> tuple[bool, int]:
        """Record a hit if under limit; return (allowed, retry_after_seconds)."""
        now = self._clock()
        cutoff = now - self.window_seconds
        with self._lock:
            if len(self._hits) > 4096:
                stale_keys = [
                    k for k, q in self._hits.items() if not q or q[-1] <= cutoff
                ]
                for stale_key in stale_keys:
                    self._hits.pop(stale_key, None)

            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                retry_after = max(1, math.ceil(self.window_seconds - (now - bucket[0])))
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        """Clear all recorded hits."""
        with self._lock:
            self._hits.clear()


creation_rate_limiter = SlidingWindowRateLimiter()


def enforce_creation_rate_limit(request: Request) -> None:
    """Enforce per-IP rate limit on public household creation endpoints."""
    client_ip = extract_client_ip(request)
    allowed, retry_after = creation_rate_limiter.check(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many households created from this network. Please wait a minute and try again.",
            headers={"Retry-After": str(retry_after)},
        )
