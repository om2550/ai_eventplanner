"""Configurable in-memory sliding-window rate limiter for FastAPI endpoints."""
import os
import threading
import time
from collections import defaultdict, deque
from typing import Callable, Deque, Dict, Tuple
from fastapi import HTTPException, Request, status

from backend.core.config import settings


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by (bucket, client_identifier)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        """Clear all recorded request timestamps (primarily for testing)."""
        with self._lock:
            self._hits.clear()

    def check(self, bucket: str, client_id: str, max_requests: int, window_seconds: int) -> Tuple[bool, int]:
        """Record a request if under limit; return (allowed, retry_after_seconds)."""
        if max_requests <= 0 or window_seconds <= 0:
            return True, 0

        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, client_id)

        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()

            if len(q) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - q[0])) + 1)
                return False, retry_after

            q.append(now)
            return True, 0


rate_limiter = SlidingWindowRateLimiter()


def _extract_client_id(request: Request) -> str:
    """Extract client IP respecting X-Forwarded-For when behind a reverse proxy."""
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit(bucket: str, max_requests_getter: Callable[[], int]):
    """FastAPI dependency enforcing per-client sliding-window rate limits."""

    def _dependency(request: Request) -> None:
        if not settings.RATE_LIMIT_ENABLED:
            return
        in_test_harness = (
            os.getenv("TESTING") == "1" or "PYTEST_CURRENT_TEST" in os.environ
        )
        if in_test_harness and os.getenv("ENABLE_RATE_LIMIT_TESTS") != "1":
            return

        limit = max_requests_getter()
        window = settings.RATE_LIMIT_WINDOW_SECONDS
        client_id = _extract_client_id(request)
        allowed, retry_after = rate_limiter.check(bucket, client_id, limit, window)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded for {bucket}. Please retry in {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )

    return _dependency
