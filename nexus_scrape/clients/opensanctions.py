"""OpenSanctions API client — global sanctions + PEP screening (free key, non-commercial)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import Entity, EntityStub, EntityType


class OpenSanctionsClient(RateLimitedClient):
    """https://api.opensanctions.org — global sanctions, PEP, and adverse media."""

    BASE_URL = "https://api.opensanctions.org"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=60 / 60, burst=60, key_prefix="opensanctions")

    def _auth_headers(self) -> dict[str, str]:
        if self.api_key:
            return {"Authorization": f"ApiKey {self.api_key}"}
        return {}

    def _build_params(self) -> dict[str, str]:
        return {}

    async def screen_entity(self, name: str) -> list[dict[str, Any]]:
        """Screen a name against all sanctions lists using search + entity detail.

        OpenSanctions doesn't have a /match endpoint. Instead we:
        1. Search /search/default for the name
        2. For each match, GET /entities/{id} to get full details including sanctions
        """
        # Search for the name
        search_data = await self.get(
            "/search/default",
            params={"q": name, "limit": 10},
        )
        results = search_data.get("results", []) or []
        if not results:
            return []

        # Fetch entity details for each match to get sanctions data
        matches = []
        for r in results:
            entity_id = r.get("id", "")
            if not entity_id:
                continue
            try:
                entity_data = await self.get(f"/entities/{entity_id}")
                # Build a match record with sanctions/PEP flags from entity properties
                sanctions = entity_data.get("properties", {}).get("sanctions", []) or []
                pep = entity_data.get("properties", {}).get("pep", [])
                adverse = entity_data.get("properties", {}).get("adverseMedia", []) or []
                match = {
                    "caption": entity_data.get("caption", ""),
                    "schema": entity_data.get("schema", ""),
                    "id": entity_id,
                    "sanctions": sanctions,
                    "pep": bool(pep),
                    "adverse_media": bool(adverse),
                    "countries": entity_data.get("properties", {}).get("countries", []),
                    "source": "opensanctions",
                }
                matches.append(match)
            except Exception:
                # Entity fetch failed — skip this match
                pass
        return matches

    async def search_sanctions(
        self, query: str, limit: int = 20
    ) -> list[EntityStub]:
        """Full-text search across sanctions databases."""
        data = await self.get(
            "/search/default",
            params={"q": query, "limit": limit},
        )
        results = data.get("results", []) or data.get("matches", [])
        return [
            EntityStub(
                type=EntityType.PERSON if r.get("schema") in ("Person", "person", "PEPFAM") else EntityType.COMPANY,
                name=r.get("caption", "") or r.get("name", ""),
                source_id=r.get("id", ""),
                properties={
                    "schemas": r.get("schema", ""),
                    "countries": r.get("countries", []),
                    "sanction_count": len(r.get("sanctions", [])),
                },
                source="opensanctions",
            )
            for r in results
            if r.get("caption") or r.get("name")
        ]

    async def get_entity(self, entity_id: str) -> dict[str, Any]:
        """Get detailed entity by OpenSanctions ID."""
        return await self.get(f"/entities/{entity_id}")
