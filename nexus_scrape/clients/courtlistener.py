"""CourtListener API client — U.S. federal/state court dockets (free key: 1000/day)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import Entity, EntityStub, EntityType


class CourtListenerClient(RateLimitedClient):
    """https://courtlistener.com/help/api/rest — federal/state court opinions & dockets."""

    BASE_URL = "https://api.courtlistener.com/api/py/v4"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=1000 / 86400, burst=50, key_prefix="courtlistener")

    def _build_headers(self) -> dict[str, str]:
        return {"Authorization": f"Token {self.api_key}"} if self.api_key else {}

    async def search_opinions(
        self, query: str, court: str | None = None, limit: int = 25
    ) -> list[dict[str, Any]]:
        """Search court opinions by text query."""
        params: dict[str, Any] = {"q": query, "per_page": limit}
        if court:
            params["court"] = court
        data = await self.get("/opinions/", params=params)
        return data.get("results", [])

    async def get_opinion_cluster(self, cluster_id: str) -> dict[str, Any]:
        """Get full opinion cluster with citations."""
        data = await self.get(f"/opinion-clusters/{cluster_id}")
        return data

    async def search_parties(
        self, query: str, limit: int = 25
    ) -> list[EntityStub]:
        """Search for parties in cases."""
        data = await self.get("/parties/", params={"q": query, "per_page": limit})
        results = data.get("results", [])
        return [
            EntityStub(
                type=EntityType.PERSON,
                name=p.get("name", ""),
                source_id=p.get("id", ""),
                properties={
                    "case_count": p.get("case_count", 0),
                    "types": p.get("types", []),
                },
                source="courtlistener",
            )
            for p in results
            if p.get("name")
        ]

    async def get_docket(self, docket_id: str) -> dict[str, Any]:
        """Get docket with all entries."""
        data = await self.get(f"/dockets/{docket_id}")
        return data

    async def get_attorney_history(self, party_name: str) -> list[dict[str, Any]]:
        """Get attorney history for a party."""
        data = await self.get("/attorneys/", params={"name": party_name})
        return data.get("results", [])
