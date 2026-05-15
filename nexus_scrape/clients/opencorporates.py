"""OpenCorporates API client — global corporate registry (free key: 200 req/month, 50/day)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.core.config import get_settings
from nexus_scrape.models import Entity, EntityStub, EntityType


class OpenCorporatesClient(RateLimitedClient):
    """https://api.opencorporates.com — companies & officers across 140+ jurisdictions."""

    BASE_URL = "https://api.opencorporates.com/v0.4"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=1 / 60, burst=1, key_prefix="opencorp")

    def _build_params(self) -> dict[str, str]:
        return {"api_token": self.api_key} if self.api_key else {}

    async def search_companies(
        self, query: str, jurisdiction: str | None = None, limit: int = 10
    ) -> list[EntityStub]:
        params = {"q": query, "per_page": limit}
        if jurisdiction:
            params["jurisdiction_code"] = jurisdiction

        data = await self.get("/companies/search", params=params)
        results = data.get("results", {}).get("companies", [])
        return [
            EntityStub(
                type=EntityType.COMPANY,
                name=c.get("name", ""),
                source_id=c.get("company_number", ""),
                properties={
                    "jurisdiction": c.get("jurisdiction_code", ""),
                    "status": c.get("current_status", ""),
                    "incorporation_date": c.get("incorporation_date", ""),
                },
                source="opencorporates",
            )
            for c in results
            if c.get("name")
        ]

    async def get_company_officers(
        self, company_slug: str, jurisdiction: str
    ) -> list[EntityStub]:
        data = await self.get(
            f"/companies/{jurisdiction}/{company_slug}/officers",
        )
        officers = data.get("results", {}).get("officers", [])
        return [
            EntityStub(
                type=EntityType.PERSON,
                name=o.get("name", ""),
                source_id=o.get("officer_id", ""),
                properties={
                    "position": o.get("position", ""),
                    "start_date": o.get("start_date", ""),
                },
                source="opencorporates",
            )
            for o in officers
            if o.get("name")
        ]

    async def get_company_network(
        self, company_slug: str, jurisdiction: str
    ) -> list[EntityStub]:
        """Fetch ownership/network data for a company."""
        data = await self.get(
            f"/companies/{jurisdiction}/{company_slug}/network",
        )
        cos = data.get("results", {}).get("companies", [])
        return [
            EntityStub(
                type=EntityType.COMPANY,
                name=c.get("name", ""),
                source_id=c.get("company_number", ""),
                properties={"relationship": c.get("relationship", "")},
                source="opencorporates",
            )
            for c in cos
            if c.get("name")
        ]
