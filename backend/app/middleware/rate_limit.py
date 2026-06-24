import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from ..redis_client import redis_client

logger = logging.getLogger("musclebros.ratelimit")

# (limit, window_seconds) per category
LIMITS = {
    "auth": (10, 60),
    "chatbot": (20, 60),
    "admin": (200, 60),
    "public": (120, 60),
}

# In-memory fallback if Redis is unavailable
_fallback: dict[str, list[float]] = {}


def _category(path: str) -> str:
    if path.startswith("/auth"):
        return "auth"
    if path.startswith("/chatbot"):
        return "chatbot"
    if path.startswith("/admin") or "/admin" in path:
        return "admin"
    return "public"


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def _sliding_window(key: str, limit: int, window: int) -> tuple[bool, int]:
    """Return (allowed, retry_after_seconds)."""
    now = time.time()
    try:
        # Redis sorted-set sliding window
        pipe = redis_client.pipeline()
        pipe.zremrangebyscore(key, 0, now - window)
        pipe.zadd(key, {f"{now}": now})
        pipe.zcard(key)
        pipe.expire(key, window)
        _, _, count, _ = await pipe.execute()
        if count > limit:
            return False, window
        return True, 0
    except Exception:
        # Fallback: in-process window
        bucket = _fallback.setdefault(key, [])
        bucket[:] = [t for t in bucket if t > now - window]
        bucket.append(now)
        if len(bucket) > limit:
            return False, window
        return True, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Skip health, docs and OPTIONS preflight
        if (
            request.method == "OPTIONS"
            or path in ("/", "/health", "/docs", "/openapi.json", "/redoc")
            or path.startswith("/docs")
        ):
            return await call_next(request)

        category = _category(path)
        limit, window = LIMITS[category]
        key = f"rl:{category}:{_client_ip(request)}"

        allowed, retry_after = await _sliding_window(key, limit, window)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please slow down."},
                headers={"Retry-After": str(retry_after)},
            )

        return await call_next(request)
