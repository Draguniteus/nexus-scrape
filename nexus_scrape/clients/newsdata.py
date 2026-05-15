"""NewsData.io API client — real-time and historical news (free tier)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig


class NewsDataClient(RateLimitedClient):
    """https://newsdata.io — real-time + historical news, free tier available."""

    BASE_URL = "https://newsdata.io/api/1"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=200 / 86400, burst=20, key_prefix="newsdata")

    def _build_params(self) -> dict[str, str]:
        return {"apikey": self.api_key}

    def _build_headers(self) -> dict[str, str]:
        return {}

    async def latest_news(
        self,
        country: str = "us",
        category: str | None = None,
        language: str = "en",
        max_results: int = 20,
    ) -> list[dict[str, Any]]:
        """Fetch latest news by country and category."""
        params: dict[str, Any] = {
            "country": country,
            "language": language,
            "size": min(max_results, 10),
        }
        if category:
            params["category"] = category

        data = await self.get("/latest/news", params=params)
        return data.get("results", []) or []

    async def search_news(
        self,
        query: str,
        language: str = "en",
        country: str = "us",
        from_date: str | None = None,
        to_date: str | None = None,
        max_results: int = 20,
    ) -> list[dict[str, Any]]:
        """Search news articles by keyword."""
        params: dict[str, Any] = {
            "q": query,
            "language": language,
            "size": min(max_results, 10),
        }
        if from_date:
            params["from_date"] = from_date
        if to_date:
            params["to_date"] = to_date

        data = await self.get("/news", params=params)
        return data.get("results", []) or []