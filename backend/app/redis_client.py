import redis.asyncio as redis

from .config import settings

redis_client: redis.Redis = redis.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True,
)


async def ping_redis() -> bool:
    try:
        return await redis_client.ping()
    except Exception:
        return False
