"""Anonymous Redis-backed fixed-window limits with a development memory fallback."""

import hashlib
import hmac
import os
import threading
import time

from fastapi import HTTPException, Request

_redis = None
_memory: dict[str, tuple[int, float]] = {}
_lock = threading.Lock()
_LIMIT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return {count, redis.call('TTL', KEYS[1])}
"""


async def initialize_rate_limiter() -> None:
    global _redis
    redis_url = os.getenv("REDIS_URL", "").strip()
    production = os.getenv("ENVIRONMENT", "development").lower() == "production"
    if production and not redis_url:
        raise RuntimeError("REDIS_URL is required in production")
    if production and not os.getenv("RATE_LIMIT_SECRET"):
        raise RuntimeError("RATE_LIMIT_SECRET is required in production")
    if redis_url:
        try:
            import redis.asyncio as redis
        except ImportError as exc:
            raise RuntimeError("Install the Redis dependency") from exc
        _redis = redis.Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3,
            health_check_interval=30,
        )
        await _redis.ping()


async def close_rate_limiter() -> None:
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None


def _fingerprint(value: str) -> str:
    secret = os.getenv("RATE_LIMIT_SECRET", "local-development-only").encode()
    return hmac.new(secret, value.encode(), hashlib.sha256).hexdigest()


def _client_fingerprint(request: Request) -> str:
    forwarded = request.headers.get("x-hearu-client")
    signature = request.headers.get("x-hearu-client-signature")
    if forwarded and signature:
        secret = os.getenv("RATE_LIMIT_SECRET", "local-development-only").encode()
        expected = hmac.new(secret, forwarded.encode(), hashlib.sha256).hexdigest()
        if hmac.compare_digest(signature, expected):
            return forwarded
    host = request.client.host if request.client else "unknown"
    return _fingerprint(host)


async def enforce_limit(
    request: Request,
    *,
    scope: str,
    session_token: str,
    limit: int,
    window_seconds: int,
) -> None:
    """Limit both the anonymous session and network peer without storing raw IDs."""
    now = time.time()
    keys = [f"hearu:limit:{scope}:peer:{_client_fingerprint(request)}"]
    if session_token:
        keys.append(f"hearu:limit:{scope}:session:{_fingerprint(session_token)}")
    if _redis is not None:
        outcomes = [
            await _redis.eval(_LIMIT_SCRIPT, 1, key, window_seconds)
            for key in keys
        ]
        counts = [(int(count), max(1, int(ttl))) for count, ttl in outcomes]
    else:
        counts = []
        with _lock:
            for key in keys:
                count, reset_at = _memory.get(key, (0, now + window_seconds))
                if now >= reset_at:
                    count, reset_at = 0, now + window_seconds
                count += 1
                _memory[key] = (count, reset_at)
                counts.append((count, max(1, int(reset_at - now))))

    blocked = [(count, retry) for count, retry in counts if count > limit]
    if blocked:
        retry_after = max(retry for _, retry in blocked)
        raise HTTPException(
            status_code=429,
            detail=f"Too many requests. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )


def reset_memory_limits() -> None:
    """Reset process-local limits for isolated unit tests."""
    with _lock:
        _memory.clear()
