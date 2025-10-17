"""
Redis configuration and connection management
"""

import redis.asyncio as redis
from typing import Optional
import structlog

from app.core.config import settings
from app.core.exceptions import ExternalServiceError

logger = structlog.get_logger()

# Global Redis client
redis_client: Optional[redis.Redis] = None


async def init_redis() -> None:
    """Initialize Redis connection"""
    global redis_client
    try:
        redis_client = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            max_connections=settings.REDIS_POOL_SIZE,
        )
        # Test connection
        await redis_client.ping()
        logger.info("Redis connection established successfully")
    except Exception as e:
        logger.error("Failed to connect to Redis", error=str(e))
        raise ExternalServiceError(f"Redis connection failed: {str(e)}")


async def close_redis() -> None:
    """Close Redis connection"""
    global redis_client
    if redis_client:
        try:
            await redis_client.close()
            logger.info("Redis connection closed")
        except Exception as e:
            logger.error("Error closing Redis connection", error=str(e))


async def get_redis_client() -> redis.Redis:
    """Get Redis client"""
    if not redis_client:
        await init_redis()
    return redis_client


class RedisCache:
    """Redis cache helper class"""

    def __init__(self, prefix: str = "quant:"):
        self.prefix = prefix

    async def get(self, key: str) -> Optional[str]:
        """Get value from cache"""
        try:
            client = await get_redis_client()
            value = await client.get(f"{self.prefix}{key}")
            if value:
                logger.debug("Cache hit", key=key)
            else:
                logger.debug("Cache miss", key=key)
            return value
        except Exception as e:
            logger.error("Redis get operation failed", error=str(e), key=key)
            return None

    async def set(
        self, key: str, value: str, expire: Optional[int] = None
    ) -> bool:
        """Set value in cache"""
        try:
            client = await get_redis_client()
            result = await client.set(f"{self.prefix}{key}", value, ex=expire)
            logger.debug("Cache set", key=key, expire=expire)
            return result
        except Exception as e:
            logger.error("Redis set operation failed", error=str(e), key=key)
            return False

    async def delete(self, key: str) -> bool:
        """Delete value from cache"""
        try:
            client = await get_redis_client()
            result = await client.delete(f"{self.prefix}{key}")
            logger.debug("Cache deleted", key=key)
            return bool(result)
        except Exception as e:
            logger.error("Redis delete operation failed", error=str(e), key=key)
            return False

    async def exists(self, key: str) -> bool:
        """Check if key exists in cache"""
        try:
            client = await get_redis_client()
            result = await client.exists(f"{self.prefix}{key}")
            return bool(result)
        except Exception as e:
            logger.error("Redis exists operation failed", error=str(e), key=key)
            return False

    async def incr(self, key: str, amount: int = 1) -> Optional[int]:
        """Increment counter"""
        try:
            client = await get_redis_client()
            result = await client.incr(f"{self.prefix}{key}", amount)
            logger.debug("Counter incremented", key=key, amount=amount, result=result)
            return result
        except Exception as e:
            logger.error("Redis incr operation failed", error=str(e), key=key)
            return None

    async def lpush(self, key: str, *values: str) -> Optional[int]:
        """Push values to list"""
        try:
            client = await get_redis_client()
            result = await client.lpush(f"{self.prefix}{key}", *values)
            logger.debug("List push", key=key, values_count=len(values))
            return result
        except Exception as e:
            logger.error("Redis lpush operation failed", error=str(e), key=key)
            return None

    async def lrange(self, key: str, start: int = 0, end: int = -1) -> Optional[list]:
        """Get range from list"""
        try:
            client = await get_redis_client()
            result = await client.lrange(f"{self.prefix}{key}", start, end)
            logger.debug("List range", key=key, start=start, end=end, count=len(result))
            return result
        except Exception as e:
            logger.error("Redis lrange operation failed", error=str(e), key=key)
            return None

    async def hset(self, name: str, key: str, value: str) -> Optional[int]:
        """Set hash field"""
        try:
            client = await get_redis_client()
            result = await client.hset(f"{self.prefix}{name}", key, value)
            logger.debug("Hash set", name=name, key=key)
            return result
        except Exception as e:
            logger.error("Redis hset operation failed", error=str(e), name=name, key=key)
            return None

    async def hget(self, name: str, key: str) -> Optional[str]:
        """Get hash field"""
        try:
            client = await get_redis_client()
            result = await client.hget(f"{self.prefix}{name}", key)
            logger.debug("Hash get", name=name, key=key, found=result is not None)
            return result
        except Exception as e:
            logger.error("Redis hget operation failed", error=str(e), name=name, key=key)
            return None


# Global cache instance
cache = RedisCache()


# Specialized cache instances
market_data_cache = RedisCache("quant:market:")
backtest_cache = RedisCache("quant:backtest:")
strategy_cache = RedisCache("quant:strategy:")
user_cache = RedisCache("quant:user:")
portfolio_cache = RedisCache("quant:portfolio:")