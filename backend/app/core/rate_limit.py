"""In-memory sliding-window rate limiter for public and authentication endpoints."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Callable
from threading import Lock
import time

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import RateLimitExceededError


class SlidingWindowRateLimiter:
    """Thread-safe sliding window rate limiter keyed by (bucket, client_ip)."""

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, *, bucket: str, key: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        bucket_key = (bucket, key)

        with self._lock:
            entries = self._hits[bucket_key]
            while entries and entries[0] <= cutoff:
                entries.popleft()

            if len(entries) >= max_requests:
                retry_after = int(entries[0] + window_seconds - now) + 1
                raise RateLimitExceededError(retry_after_seconds=retry_after)

            entries.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def get_client_ip(request: Request) -> str:
    """Extract client IP safely (first X-Forwarded-For hop if behind trusted proxy, else peer)."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first_hop = forwarded.split(",")[0].strip()
        if first_hop:
            return first_hop[:64]
    if request.client and request.client.host:
        return request.client.host[:64]
    return "unknown"


def rate_limit_dependency(
    *, bucket: str, max_requests_attr: str, window_seconds_attr: str
) -> Callable[[Request], None]:
    """Build a FastAPI dependency that enforces rate limits configured in Settings."""

    def _enforce(request: Request) -> None:
        settings = get_settings()
        if not settings.RATE_LIMIT_ENABLED:
            return
        max_requests = int(getattr(settings, max_requests_attr))
        window_seconds = int(getattr(settings, window_seconds_attr))
        rate_limiter.check(
            bucket=bucket,
            key=get_client_ip(request),
            max_requests=max_requests,
            window_seconds=window_seconds,
        )

    return _enforce
