from redis import Redis
from redis import asyncio as aioredis
from app.settings import settings


async_redis_client: aioredis.Redis = aioredis.from_url(
    url=settings.REDIS_URL,
    encoding=settings.GLOBAL_ENCODING
)

redis_client: Redis = Redis.from_url(
    url=settings.REDIS_URL,
    encoding=settings.GLOBAL_ENCODING
)