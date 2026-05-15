"""Federal Register API client — U.S. government notices (no auth)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import EntityStub, EntityType


class FederalRegisterClient(RateLimitedClient):
    """https://www.federalregister.gov/api/v1 — U.S. Federal Register daily journal."""

    BASE_URL = "https://www.federalregister.gov/api/v1"
    AUTH_TYPE = "none"

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=10 / 60, burst=10, key_prefix="fedreg")

    async def search_documents(
        self, query: str, condition: str | None = None, limit: int = 25
    ) -> list[dict[str, Any]]:
        """Search federal register documents."""
        params: dict[str, Any] = {"query": query, "per_page": limit}
        if condition:
            params["conditions"] = condition
        data = await self.get("/documents", params=params)
        return data.get("results", [])

    async def get_agency(self, agency_slug: str) -> dict[str, Any]:
        """Get agency details."""
        return await self.get(f"/agencies/{agency_slug}")

    async def search_agencies(self, query: str) -> list[dict[str, Any]]:
        """Search for agencies."""
        data = await self.get("/agencies", params={"query": query})
        return data.get("agencies", [])
