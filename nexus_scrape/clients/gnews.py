"""GNews API client — worldwide news across 80k+ sources (free tier)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig


class GNewsClient(RateLimitedClient):
    """https://gnews.io — global news, 80k+ sources, free development tier."""

    BASE_URL = "https://gnews.io/api/v4"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=60 / 60, burst=20, key_prefix="gnews")

    def _build_params(self) -> dict[str, str]:
        return {"token": self.api_key}

    def _build_headers(self) -> dict[str, str]:
        return {}

    async def top_headlines(
        self,
        topic: str | None = None,
        country: str = "us",
        lang: str = "en",
        max_results: int = 20,
    ) -> list[dict[str, Any]]:
        """Fetch top headlines by topic or country."""
        params: dict[str, Any] = {
            "lang": lang,
            "country": country,
            "max": max_results,
        }
        if topic:
            params["topic"] = topic
            del params["country"]

        data = await self.get("/top-headlines", params=params)
        return data.get("articles", []) or []

    async def search(
        self,
        query: str,
        lang: str = "en",
        country: str | None = None,
        max_results: int = 20,
    ) -> list[dict[str, Any]]:
        """Full-text search across all GNews articles."""
        params: dict[str, Any] = {
            "q": query,
            "lang": lang,
            "max": max_results,
        }
        if country:
            params["country"] = country

        data = await self.get("/search", params=params)
        return data.get("articles", []) or []