import time
from typing import Any, Dict, Optional
import redis.asyncio as aioredis
from app.core.config import settings
from app.core.logging import logger


class InMemoryCacheFallback:
    """In-memory cache fallback providing Redis-like async methods for local/test runs."""
    def __init__(self):
        self._store: Dict[str, tuple[Any, Optional[float]]] = {}

    async def get(self, key: str) -> Optional[str]:
        if key in self._store:
            val, expiry = self._store[key]
            if expiry is None or expiry > time.time():
                return val
            del self._store[key]
        return None

    async def set(self, key: str, value: Any, ex: Optional[int] = None) -> bool:
        expiry = (time.time() + ex) if ex else None
        self._store[key] = (str(value), expiry)
        return True

    async def delete(self, key: str) -> int:
        if key in self._store:
            del self._store[key]
            return 1
        return 0

    async def incr(self, key: str) -> int:
        val = await self.get(key)
        new_val = int(val) + 1 if val else 1
        await self.set(key, str(new_val))
        return new_val

    async def expire(self, key: str, seconds: int) -> bool:
        if key in self._store:
            val, _ = self._store[key]
            self._store[key] = (val, time.time() + seconds)
            return True
        return False

    async def ping(self) -> bool:
        return True

    async def close(self):
        self._store.clear()


class RedisClientWrapper:
    def __init__(self):
        self._redis = None
        self._fallback = InMemoryCacheFallback()
        self._is_fallback = False

    async def get_client(self):
        if not settings.REDIS_ENABLED:
            return self._fallback

        if self._redis is None and not self._is_fallback:
            try:
                client = aioredis.from_url(
                    settings.REDIS_URL,
                    encoding="utf-8",
                    decode_responses=True,
                    socket_connect_timeout=2.0,
                )
                await client.ping()
                self._redis = client
                logger.info("Connected to Redis server successfully.")
            except Exception as e:
                logger.warning(
                    "Redis server unreachable. Falling back to in-memory cache.",
                    error=str(e),
                )
                self._is_fallback = True
                self._redis = self._fallback

        return self._redis or self._fallback

    @staticmethod
    def tenant_key(tenant_id: str, domain: str, key: str) -> str:
        """Construct a strictly isolated tenant-namespaced key."""
        return f"nexus:{tenant_id}:{domain}:{key}"


redis_wrapper = RedisClientWrapper()


async def get_cache():
    return await redis_wrapper.get_client()
