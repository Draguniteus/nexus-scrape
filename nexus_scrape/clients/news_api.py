"""NewsAPI.org client — US and worldwide headlines (free tier: 100 req/day)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig


class NewsAPIClient(RateLimitedClient):
    """https://newsapi.org — US/world headlines, 100 req/day free."""

    BASE_URL = "https://newsapi.org/v2"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=100 / 86400, burst=10, key_prefix="newsapi")

    def _build_params(self) -> dict[str, str]:
        return {"apiKey": self.api_key}

    def _build_headers(self) -> dict[str, str]:
        return {}

    async def top_headlines(
        self,
        country: str = "us",
        category: str | None = None,
        query: str | None = None,
        page_size: int = 20,
    ) -> list[dict[str, Any]]:
        """Fetch top headlines for a country or by keyword."""
        params: dict[str, Any] = {
            "country": country,
            "pageSize": page_size,
        }
        if category:
            params["category"] = category
        if query:
            params["q"] = query
            del params["country"]  # query search overrides country

        data = await self.get("/top-headlines", params=params)
        return data.get("articles", []) or []

    async def search_news(
        self,
        query: str,
        from_date: str | None = None,
        to_date: str | None = None,
        language: str = "en",
        sort_by: str = "publishedAt",
        page_size: int = 20,
    ) -> list[dict[str, Any]]:
        """Full-text news search with date range filter."""
        params: dict[str, Any] = {
            "q": query,
            "language": language,
            "sortBy": sort_by,
            "pageSize": page_size,
        }
        if from_date:
            params["from"] = from_date
        if to_date:
            params["to"] = to_date

        data = await self.get("/everything", params=params)
        return data.get("articles", []) or []