"""PatentsView API client — U.S. patent networks (no auth)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import EntityStub, EntityType


class PatentsViewClient(RateLimitedClient):
    """https://patentsview.org/apis/modeling-data — U.S. patent inventor/assignee networks."""

    BASE_URL = "https://api.patentsview.org/api/v1"
    AUTH_TYPE = "none"

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=10 / 60, burst=10, key_prefix="patentsview")

    async def search_inventors(
        self, query: str, limit: int = 25
    ) -> list[EntityStub]:
        """Search for inventors by name."""
        data = await self.post(
            "/inventor/search",
            json={
                "queries": [{
                    "inventor_name_first": query,
                    "limit": limit,
                }],
                "format": "json",
            },
        )
        inventors = data.get("response", {}).get("docs", [])
        return [
            EntityStub(
                type=EntityType.PERSON,
                name=f"{i.get('inventor_first_name', '')} {i.get('inventor_last_name', '')}".strip(),
                source_id=i.get("inventor_key", ""),
                properties={
                    "patent_count": i.get("patents_count", 0),
                    "city": i.get("inventor_city", ""),
                    "state": i.get("inventor_state", ""),
                },
                source="patentsview",
            )
            for i in inventors
        ]

    async def search_assignees(
        self, query: str, limit: int = 25
    ) -> list[EntityStub]:
        """Search for assignees (companies) by name."""
        data = await self.post(
            "/assignee/search",
            json={
                "queries": [{
                    "assignee_organization": query,
                    "limit": limit,
                }],
                "format": "json",
            },
        )
        assignees = data.get("response", {}).get("docs", [])
        return [
            EntityStub(
                type=EntityType.COMPANY,
                name=a.get("assignee_organization", ""),
                source_id=a.get("assignee_key", ""),
                properties={
                    "patent_count": a.get("patents_count", 0),
                    "location": a.get("assignee_city", ""),
                },
                source="patentsview",
            )
            for a in assignees
            if a.get("assignee_organization")
        ]

    async def get_patent_inventor_network(
        self, patent_id: str
    ) -> list[EntityStub]:
        """Get inventor co-inventor network for a patent."""
        data = await self.post(
            "/patent/search",
            json={
                "queries": [{"patent_number": patent_id}],
                "format": "json",
                "include": ["inventor"] * 1,
            },
        )
        inventors = data.get("response", {}).get("docs", [{}])[0].get("inventor_key", [])
        return [
            EntityStub(
                type=EntityType.PERSON,
                name=i if isinstance(i, str) else i.get("inventor_first_name", ""),
                source_id=i if isinstance(i, str) else i.get("inventor_key", ""),
                source="patentsview",
            )
            for i in inventors
        ]
