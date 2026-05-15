"""NewsCatcher API client — deep article search (2,000 free credits)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig


class NewsCatcherClient(RateLimitedClient):
    """https://newscatcherapi.com/ — global article search, 2,000 free credits."""

    BASE_URL = "https://api.newscatcherapi.com/v2"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=2000 / 86400, burst=50, key_prefix="newscatcher")

    def _build_headers(self) -> dict[str, str]:
        return {"x-api-key": self.api_key}

    def _build_params(self) -> dict[str, str]:
        return {}

    async def search(
        self,
        query: str,
        lang: str = "en",
        countries: str = "US",
        topic: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
        max_results: int = 20,
    ) -> list[dict[str, Any]]:
        """Search articles by keyword with filters."""
        params: dict[str, Any] = {
            "q": query,
            "lang": lang,
            "countries": countries,
            "page_size": max_results,
        }
        if topic:
            params["topic"] = topic
        if from_date:
            params["from"] = from_date
        if to_date:
            params["to"] = to_date

        data = await self.get("/search", params=params)
        return data.get("articles", []) or []

    async def latest_articles(
        self,
        lang: str = "en",
        countries: str = "US",
        max_results: int = 20,
    ) -> list[dict[str, Any]]:
        """Fetch latest articles across all topics."""
        params = {
            "lang": lang,
            "countries": countries,
            "page_size": max_results,
        }
        data = await self.get("/latest_headlines", params=params)
        return data.get("articles", []) or []