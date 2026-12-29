"""Thread-safe sliding-window rate limiter supporting optional Redis and bounded memory fallback."""

from collections import defaultdict, deque
from collections.abc import Callable
import logging
from threading import Lock
import time
import uuid

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)


class SlidingWindowRateLimiter:
    """Sliding-window rate limiter backed by Redis (if REDIS_URL is set) or bounded local memory."""

    def __init__(self, max_buckets: int = 10_000) -> None:
        self._events: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = Lock()
        self._last_sweep = 0.0
        self._max_buckets = max_buckets
        self._redis_url: str | None = None
        self._redis_client = None

    def _get_redis(self):
        url = get_settings().REDIS_URL.strip()
        if not url:
            return None
        if self._redis_client is not None and self._redis_url == url:
            return self._redis_client
        try:
            import redis

            self._redis_client = redis.Redis.from_url(
                url, decode_responses=True, socket_timeout=1.5
            )
            self._redis_url = url
            return self._redis_client
        except Exception as exc:
            logger.warning("Redis rate limiter unavailable; using local memory: %s", exc)
            return None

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

    def _check_redis(
        self, client, key: str, client_ip: str, max_requests: int, window_seconds: int
    ) -> int:
        now_ms = int(time.time() * 1000)
        cutoff_ms = now_ms - window_seconds * 1000
        redis_key = f"dalil:rl:{key}:{client_ip}"
        member = f"{now_ms}:{uuid.uuid4().hex}"
        pipe = client.pipeline(transaction=True)
        pipe.zremrangebyscore(redis_key, 0, cutoff_ms)
        pipe.zcard(redis_key)
        pipe.zadd(redis_key, {member: now_ms})
        pipe.expire(redis_key, window_seconds + 5)
        _removed, current_count, _added, _exp = pipe.execute()
        if int(current_count) >= max_requests:
            client.zrem(redis_key, member)
            raise AppError(
                status_code=429,
                code="rate_limit_exceeded",
                message="Too many requests. Please wait before trying again.",
                details={"retry_after_seconds": window_seconds},
                headers={"Retry-After": str(window_seconds)},
            )
        return max(0, max_requests - int(current_count) - 1)

    def check(self, key: str, client_ip: str, max_requests: int, window_seconds: int = 60) -> int:
        """Record a request or raise AppError(429) if the limit is exceeded."""
        redis_client = self._get_redis()
        if redis_client is not None:
            try:
                return self._check_redis(redis_client, key, client_ip, max_requests, window_seconds)
            except AppError:
                raise
            except Exception as exc:
                logger.warning("Redis rate check failed; falling back to local memory: %s", exc)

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
