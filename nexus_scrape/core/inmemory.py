"""
In-memory rate limiter — drop-in replacement for Redis TokenBucket.
Uses a simple sliding-window counter per key. No Redis required.
"""

from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class RateLimitConfig:
    requests_per_second: float
    burst: int = 1
    key_prefix: str = "nexus:ratelimit"


class InMemoryBucket:
    """Simple in-memory token bucket. No Redis required."""

    def __init__(self, config: RateLimitConfig):
        self._config = config
        self._tokens: float = float(config.burst)
        self._last_refill: float = time.time()

    def _refill(self) -> None:
        now = time.time()
        elapsed = now - self._last_refill
        self._tokens = min(self._config.burst, self._tokens + elapsed * self._config.requests_per_second)
        self._last_refill = now

    async def acquire(self, requested: int = 1) -> bool:
        self._refill()
        if self._tokens >= requested:
            self._tokens -= requested
            return True
        return False

    async def wait_for_token(self, requested: int = 1) -> None:
        while not await self.acquire(requested):
            await asyncio.sleep(random.uniform(0.05, 0.2))
