"""USAspending.gov API client — U.S. federal spending (no auth)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import Entity, EntityStub, EntityType


class USAspendingClient(RateLimitedClient):
    """https://api.usaspending.gov — U.S. federal contracts, grants, loans."""

    BASE_URL = "https://api.usaspending.gov/api/v2"
    AUTH_TYPE = "none"

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=20 / 60, burst=20, key_prefix="usaspending")

    async def search_recipients(
        self, query: str, limit: int = 25
    ) -> list[EntityStub]:
        """Search federal recipients (companies/persons receiving funds)."""
        data = await self.post(
            "/autocomplete/recipient/",
            json={"search_text": query},
        )
        results = data.get("results", [])
        return [
            EntityStub(
                type=EntityType.COMPANY if r.get("recipient_level") != "individual" else EntityType.PERSON,
                name=r.get("recipient_name", ""),
                source_id=r.get("uei", "") or r.get("duns", ""),
                properties={
                    "uei": r.get("uei", ""),
                    "duns": r.get("duns", ""),
                },
                source="usaspending",
            )
            for r in results
            if r.get("recipient_name")
        ]

    async def get_agency_spending(
        self, agency_id: str | None = None, limit: int = 25
    ) -> list[dict[str, Any]]:
        """Get agency-level spending totals."""
        params = {"limit": limit}
        if agency_id:
            params["awarding_agency_id"] = agency_id
        data = await self.get("/agency/spending", params=params)
        return data.get("results", [])

    async def get_contract_awards(
        self, recipient_duns: str | None = None, limit: int = 25
    ) -> list[dict[str, Any]]:
        """Get contract awards for a recipient."""
        params = {"limit": limit}
        if recipient_duns:
            params["recipient_duns"] = recipient_duns
        data = await self.get("/contract_awards", params=params)
        return data.get("results", [])

    async def get_disaster_recovery(self, limit: int = 25) -> list[dict[str, Any]]:
        """Get disaster/emergency funding (COVID, etc.)."""
        data = await self.get("/disaster/recipients", params={"limit": limit})
        return data.get("results", [])
