"""Wikipedia API client — biographical and entity data (no auth)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import EntityStub, EntityType


class WikipediaClient(RateLimitedClient):
    """https://en.wikipedia.org/w/api.php — biographical and entity data."""

    BASE_URL = "https://en.wikipedia.org/w/api.php"
    AUTH_TYPE = "none"

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=10 / 60, burst=10, key_prefix="wikipedia")

    async def search(self, query: str, limit: int = 25) -> list[dict[str, Any]]:
        """Search Wikipedia by title."""
        data = await self.get("", params={
            "action": "opensearch",
            "search": query,
            "limit": limit,
            "format": "json",
        })
        # Returns [query, titles, descriptions, urls]
        titles = data[1] if isinstance(data, list) else data.get("query", [])
        descriptions = data[2] if isinstance(data, list) else []
        urls = data[3] if isinstance(data, list) else []
        return [
            {"title": t, "description": descriptions[i] if i < len(descriptions) else "", "url": urls[i] if i < len(urls) else ""}
            for i, t in enumerate(titles)
        ]

    async def get_page_summary(self, title: str) -> dict[str, Any]:
        """Get page summary/extract."""
        data = await self.get("", params={
            "action": "query",
            "titles": title,
            "prop": "extracts",
            "exintro": True,
            "explaintext": True,
            "format": "json",
        })
        pages = data.get("query", {}).get("pages", {})
        for page_id, page_data in pages.items():
            if page_id != "-1":
                return page_data
        return {}

    async def get_page_categories(self, title: str) -> list[str]:
        """Get categories for a page."""
        data = await self.get("", params={
            "action": "query",
            "titles": title,
            "prop": "categories",
            "format": "json",
        })
        pages = data.get("query", {}).get("pages", {})
        for page_data in pages.values():
            return [c.get("title", "") for c in page_data.get("categories", [])]
        return []
