"""FEC Open API client — U.S. campaign finance (free key)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import Entity, EntityStub, EntityType


class FECClient(RateLimitedClient):
    """https://api.open.fec.gov/developers/ — U.S. campaign finance contributions."""

    BASE_URL = "https://api.open.fec.gov/v1"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=10 / 60, burst=10, key_prefix="fec")

    def _build_params(self) -> dict[str, str]:
        return {"api_key": self.api_key} if self.api_key else {}

    async def search_candidates(
        self, query: str | None = None, cycle: int | None = None, limit: int = 25
    ) -> list[EntityStub]:
        """Search for candidates by name."""
        params: dict[str, Any] = {"per_page": limit}
        if query:
            params["q"] = query
        if cycle:
            params["cycle"] = cycle

        data = await self.get("/candidates/search", params=params)
        results = data.get("results", [])
        return [
            EntityStub(
                type=EntityType.PERSON,
                name=c.get("name", ""),
                source_id=c.get("candidate_id", ""),
                properties={
                    "office": c.get("office", ""),
                    "party": c.get("party", ""),
                    "state": c.get("state", ""),
                    "cycle": c.get("active_cycles", []),
                },
                source="fec",
            )
            for c in results
            if c.get("name")
        ]

    async def get_candidate_committees(self, candidate_id: str) -> list[dict[str, Any]]:
        """Get committees associated with a candidate."""
        data = await self.get(f"/candidate/{candidate_id}/committees")
        return data.get("results", [])

    async def get_individual_contributions(
        self, committee_id: str, limit: int = 25
    ) -> list[dict[str, Any]]:
        """Get itemized individual contributions to a committee."""
        data = await self.get(
            f"/schedules/schedule_e",
            params={"committee_id": committee_id, "per_page": limit},
        )
        return data.get("results", [])

    async def get_committee_details(self, committee_id: str) -> dict[str, Any]:
        """Get committee details."""
        data = await self.get(f"/committee/{committee_id}")
        return data.get("results", [{}])[0]

    async def get_large_contributions(
        self, committee_id: str | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        """Get large bundled contributions."""
        params = {"per_page": limit}
        if committee_id:
            params["committee_id"] = committee_id
        data = await self.get("/schedules/schedule_e", params=params)
        return data.get("results", [])
