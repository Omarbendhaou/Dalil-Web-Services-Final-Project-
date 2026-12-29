"""Thread-safe sliding-window in-memory rate limiter for sensitive endpoints."""

from collections import defaultdict, deque
from collections.abc import Callable
from threading import Lock
import time

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError


class SlidingWindowRateLimiter:
    """In-memory sliding-window rate limiter keyed by (scope, client_ip) with stale-key eviction."""

    def __init__(self, max_buckets: int = 10_000) -> None:
        self._events: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = Lock()
        self._last_sweep = 0.0
        self._max_buckets = max_buckets

    def _sweep_expired_locked(self, now: float, window_seconds: int) -> None:
        if now - self._last_sweep < max(30, window_seconds) and len(self._events) < self._max_buckets:
            return
        cutoff = now - window_seconds
        empty_keys: list[tuple[str, str]] = []
        for bucket_key, timestamps in self._events.items():
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()
            if not timestamps:
                empty_keys.append(bucket_key)
        for bucket_key in empty_keys:
            del self._events[bucket_key]
        while len(self._events) >= self._max_buckets:
            oldest_key = next(iter(self._events))
            del self._events[oldest_key]
        self._last_sweep = now

    def check(self, key: str, client_ip: str, max_requests: int, window_seconds: int = 60) -> int:
        """Record a request or raise AppError(429) if the limit is exceeded."""
        now = time.monotonic()
        bucket_key = (key, client_ip)
        with self._lock:
            self._sweep_expired_locked(now, window_seconds)
            timestamps = self._events[bucket_key]
            cutoff = now - window_seconds
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()
            if len(timestamps) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - timestamps[0])) + 1)
                raise AppError(
                    status_code=429,
                    code="rate_limit_exceeded",
                    message="Too many requests. Please wait before trying again.",
                    details={"retry_after_seconds": retry_after},
                    headers={"Retry-After": str(retry_after)},
                )
            timestamps.append(now)
            return max_requests - len(timestamps)

    def reset(self) -> None:
        """Clear all recorded request timestamps (used in automated tests)."""
        with self._lock:
            self._events.clear()
            self._last_sweep = 0.0


rate_limiter = SlidingWindowRateLimiter()


def extract_client_ip(request: Request) -> str:
    """Determine client IP safely without blindly trusting spoofable headers."""
    settings = get_settings()
    if settings.TRUST_PROXY_HEADERS:
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit(scope: str, max_requests: int | None = None, window_seconds: int = 60) -> Callable:
    """FastAPI dependency enforcing per-IP sliding-window rate limiting."""

    def dependency(request: Request) -> None:
        settings = get_settings()
        limit = max_requests if max_requests is not None else settings.RATE_LIMIT_AUTH_PER_MINUTE
        client_ip = extract_client_ip(request)
        rate_limiter.check(scope, client_ip, max_requests=limit, window_seconds=window_seconds)

    return dependency
