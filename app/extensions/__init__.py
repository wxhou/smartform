from typing import Generator, AsyncGenerator
from slowapi import Limiter
from slowapi.util import get_ipaddr
from .db import session, async_session, AsyncSession
from .cache import async_redis_client, redis_client, Redis, aioredis
from .mongo import mongo_client, async_mongo_client, MongoClient


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """数据库"""
    async with async_session() as _session:
        yield _session


def get_redis() -> Generator[aioredis.Redis, None, None]:
    """获取Redis链接"""
    return async_redis_client


def get_mongo() -> MongoClient:
    """获取MongoDB链接"""
    return async_mongo_client


limiter = Limiter(key_func=get_ipaddr)