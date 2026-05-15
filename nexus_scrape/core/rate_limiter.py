"""Token-bucket rate limiter backed by Redis."""

from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass

import redis.asyncio as aioredis


@dataclass(frozen=True)
class RateLimitConfig:
    requests_per_second: float
    burst: int = 1
    key_prefix: str = "nexus:ratelimit"


class TokenBucket:
    """Redis-backed async token bucket using Lua script for atomic operations."""

    LUA = """
    local key = KEYS[1]
    local rate = tonumber(ARGV[1])
    local capacity = tonumber(ARGV[2])
    local now = tonumber(ARGV[3])
    local requested = tonumber(ARGV[4])

    local data = redis.call('HMGET', key, 'tokens', 'last_refill')
    local tokens = tonumber(data[1]) or capacity
    local last_refill = tonumber(data[2]) or now

    local elapsed = now - last_refill
    tokens = math.min(capacity, tokens + elapsed * rate)
    last_refill = now

    if tokens >= requested then
        tokens = tokens - requested
        redis.call('HMSET', key, 'tokens', tokens, 'last_refill', last_refill)
        redis.call('EXPIRE', key, 3600)
        return 1
    else
        redis.call('HMSET', key, 'tokens', tokens, 'last_refill', last_refill)
        redis.call('EXPIRE', key, 3600)
        return 0
    end
    """

    def __init__(self, redis_client: aioredis.Redis, config: RateLimitConfig):
        self._redis = redis_client
        self._config = config
        self._sha: str | None = None

    async def _load(self) -> str:
        if self._sha is None:
            self._sha = await self._redis.script_load(self.LUA)
        return self._sha

    async def acquire(self, requested: int = 1) -> bool:
        now = time.time()
        sha = await self._load()
        try:
            result = await self._redis.evalsha(
                sha, 1,
                f"nexus:ratelimit:{self._config.key_prefix}",
                str(self._config.requests_per_second),
                str(self._config.burst),
                str(now),
                str(requested),
            )
            return result == 1
        except aioredis.exceptions.NoScript:
            self._sha = None
            sha = await self._load()
            result = await self._redis.evalsha(
                sha, 1,
                f"nexus:ratelimit:{self._config.key_prefix}",
                str(self._config.requests_per_second),
                str(self._config.burst),
                str(now),
                str(requested),
            )
            return result == 1

    async def wait_for_token(self, requested: int = 1) -> None:
        while not await self.acquire(requested):
            await asyncio.sleep(random.uniform(0.05, 0.2))
