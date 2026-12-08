from app.core.exceptions import RateLimitExceededError
from app.core.redis import get_cache


class RateLimiter:
    @staticmethod
    async def check_rate_limit(key: str, limit: int = 60, window_seconds: int = 60):
        """Sliding window counter using Redis/in-memory cache."""
        cache = await get_cache()
        full_key = f"ratelimit:{key}"
        current_count = await cache.incr(full_key)
        if current_count == 1:
            await cache.expire(full_key, window_seconds)

        if current_count > limit:
            raise RateLimitExceededError(
                f"Rate limit exceeded: max {limit} requests per {window_seconds}s."
            )


rate_limiter = RateLimiter()
