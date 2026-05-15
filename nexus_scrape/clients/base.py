"""Rate-limited async HTTP client base with Redis token-bucket."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass
from typing import Any

import aiohttp
import tenacity
from aiohttp import ClientSession, ClientTimeout

from nexus_scrape.core import metrics as _metrics

logger = logging.getLogger(__name__)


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

    def __init__(
        self,
        redis_client: "redis.Redis",
        config: RateLimitConfig,
    ):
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
        except self._redis.exceptions.NoScript:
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


class RateLimitedClient:
    """Base class for all API clients with Redis token-bucket or in-memory rate limiting.

    Each subclass must:
        1. Set BASE_URL and AUTH_TYPE
        2. Override _rate_limit_config() returning a RateLimitConfig
        3. Override _build_headers() / _build_auth() / _build_params() as needed
    """

    BASE_URL: str = ""
    AUTH_TYPE: str = "none"

    def __init__(
        self,
        api_key: str | None = None,
        redis_client: "redis.Redis | None" = None,
        rate_limit: RateLimitConfig | None = None,
        timeout: float = 30.0,
    ):
        self.api_key = api_key or ""
        self._redis = redis_client
        self._bucket: TokenBucket | InMemoryBucket | None = None
        self._timeout = timeout
        self._session: ClientSession | None = None
        self._rate_limit = rate_limit or self._rate_limit_config()

        if redis_client is not None:
            self._bucket = TokenBucket(redis_client, self._rate_limit)
        else:
            self._bucket = InMemoryBucket(self._rate_limit)

    def _rate_limit_config(self) -> RateLimitConfig:
        """Override in subclass to set per-client rate limits."""
        return RateLimitConfig(requests_per_second=10.0, burst=10)

    def _build_headers(self) -> dict[str, str]:
        return {}

    def _build_auth(self) -> aiohttp.BasicAuth | None:
        return None

    def _build_params(self) -> dict[str, str]:
        return {}

    @property
    def _bucket_key(self) -> str:
        return f"nexus:ratelimit:{self.__class__.__name__}"

    async def _ensure_session(self) -> ClientSession:
        if self._session is None or self._session.closed:
            self._session = ClientSession(
                timeout=ClientTimeout(total=self._timeout),
                headers=self._build_headers(),
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
        if self._redis:
            await self._redis.aclose()

    async def _wait_for_token(self) -> None:
        """Block until a token is available from the bucket."""
        if self._bucket:
            t0 = time.monotonic()
            await self._bucket.wait_for_token()
            elapsed = time.monotonic() - t0
            _metrics.nexus_rate_limit_wait_seconds.labels(
                client=self.__class__.__name__,
            ).observe(elapsed)

    def _auth_headers(self) -> dict[str, str]:
        """Extra headers injected just before the request (bypasses session headers).

        Override to inject per-request auth headers that can't wait for session creation.
        """
        return {}

    @tenacity.retry(
        reraise=True,
        stop=tenacity.stop_after_attempt(5),
        wait=tenacity.wait_exponential(multiplier=1, min=1, max=60),
    )
    async def _do_request(
        self,
        method: str,
        path: str,
        params: dict[str, str] | None = None,
        json: dict | None = None,
        retry_on: tuple[int, ...] = (429, 502, 503, 504),
    ) -> dict[str, Any]:
        # Apply rate limiting before each request
        await self._wait_for_token()

        t0 = time.monotonic()
        session = await self._ensure_session()
        url = f"{self.BASE_URL}{path}"
        auth = self._build_auth()

        # Merge session headers with per-request auth headers
        headers = {**session.headers, **self._auth_headers()}

        async with session.request(
            method,
            url,
            params={**self._build_params(), **(params or {})},
            json=json,
            auth=auth,
            headers=headers,
        ) as resp:
            elapsed = time.monotonic() - t0
            _metrics.nexus_api_request_duration_seconds.labels(
                endpoint=path,
                method=method,
            ).observe(elapsed)

            if resp.status == 429:
                body = await resp.text()
                if "exceeded its rate limit for the month" in body.lower():
                    # Hard monthly cap — stop retrying immediately, return empty
                    logger.warning(f"OpenSanctions monthly cap hit, returning empty results")
                    return {"results": [], "matches": []}
                raise tenacity.TryAgain
            # Log 429 vs other errors distinctly for debugging
            if resp.status >= 400:
                body = await resp.text()
                logger.warning(f"API error {resp.status} for {method} {path}: {body[:200]}")
            resp.raise_for_status()
            return await resp.json()

    async def get(
        self, path: str, params: dict[str, str] | None = None
    ) -> dict[str, Any]:
        return await self._do_request("GET", path, params=params)

    async def post(
        self, path: str, json: dict | None = None
    ) -> dict[str, Any]:
        return await self._do_request("POST", path, json=json)


import redis
