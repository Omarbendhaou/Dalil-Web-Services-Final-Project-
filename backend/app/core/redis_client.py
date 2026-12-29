"""Shared optional Redis client, single-use JTI replay store, and distributed lock helpers."""

from __future__ import annotations

import logging
from threading import Lock
import time

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_redis_lock = Lock()
_cached_redis_url: str | None = None
_cached_redis_client = None


def get_optional_redis_client():
    """Return a cached Redis client when REDIS_URL is configured, else None."""
    global _cached_redis_url, _cached_redis_client
    url = get_settings().REDIS_URL.strip()
    if not url:
        return None
    with _redis_lock:
        if _cached_redis_client is not None and _cached_redis_url == url:
            return _cached_redis_client
        try:
            import redis

            _cached_redis_client = redis.Redis.from_url(
                url, decode_responses=True, socket_timeout=1.5
            )
            _cached_redis_url = url
            return _cached_redis_client
        except Exception as exc:
            logger.warning("Redis unavailable; using in-process fallback: %s", exc)
            return None


def claim_single_use_jti(
    *,
    redis_prefix: str,
    jti: str,
    exp_ts: float,
    local_store: dict[str, float],
    lock: Lock,
    max_entries: int = 50_000,
    redis_client=None,
) -> bool:
    """Claim a single-use JTI atomically; returns True if newly claimed, False on replay."""
    if not jti:
        return False
    now_ts = time.time()
    ttl_remaining = max(1, int(exp_ts - now_ts))

    client = redis_client if redis_client is not None else get_optional_redis_client()
    if client is not None:
        try:
            return bool(client.set(f"{redis_prefix}:{jti}", "1", nx=True, ex=ttl_remaining))
        except Exception as exc:
            logger.warning("Redis JTI claim failed (%s); falling back to local memory: %s", redis_prefix, exc)

    with lock:
        expired = [k for k, stored_exp in local_store.items() if stored_exp <= now_ts]
        for k in expired:
            del local_store[k]
        while len(local_store) >= max_entries:
            oldest_key = next(iter(local_store))
            del local_store[oldest_key]
        if jti in local_store:
            return False
        local_store[jti] = exp_ts
        return True


def try_acquire_distributed_lock(lock_key: str, ttl_seconds: int, owner_id: str) -> bool:
    """Acquire a short-lived NX lock in Redis if configured; return True when Redis is unset."""
    client = get_optional_redis_client()
    if client is None:
        return True
    try:
        return bool(client.set(lock_key, owner_id, nx=True, ex=max(5, ttl_seconds)))
    except Exception as exc:
        logger.warning("Redis lock check failed (%s); skipping lock: %s", lock_key, exc)
        return True
