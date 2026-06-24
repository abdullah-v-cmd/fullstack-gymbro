import logging
import uuid
from datetime import datetime, timezone

from ..redis_client import redis_client

logger = logging.getLogger("musclebros.subscription")


def cache_key(user_id: uuid.UUID) -> str:
    return f"sub:active:{user_id}"


async def cache_active_subscription(user_id: uuid.UUID, expires_at: datetime) -> None:
    """Cache active status with TTL = seconds until expiry."""
    try:
        now = datetime.now(timezone.utc)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        ttl = int((expires_at - now).total_seconds())
        if ttl > 0:
            await redis_client.set(cache_key(user_id), "active", ex=ttl)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis cache set failed: %s", exc)


async def invalidate_subscription_cache(user_id: uuid.UUID) -> None:
    try:
        await redis_client.delete(cache_key(user_id))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Redis cache delete failed: %s", exc)


async def is_active_cached(user_id: uuid.UUID) -> bool:
    try:
        return bool(await redis_client.get(cache_key(user_id)))
    except Exception:
        return False
