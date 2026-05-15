"""DomainsDB.info API client — domain/WHOIS search (no auth)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import EntityStub, EntityType


class DomainsDBClient(RateLimitedClient):
    """https://api.domainsdb.info — registered domain names across TLDs."""

    BASE_URL = "https://api.domainsdb.info/v1"
    AUTH_TYPE = "none"

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=20 / 60, burst=20, key_prefix="domainsdb")

    async def search_domains(
        self, query: str, zone: str | None = None, limit: int = 25
    ) -> list[EntityStub]:
        """Search for domains containing query string."""
        params: dict[str, Any] = {"search": query, "limit": limit}
        if zone:
            params["zone"] = zone

        data = await self.get("/domains", params=params)
        results = data.get("domains", [])
        return [
            EntityStub(
                type=EntityType.DOMAIN,
                name=d.get("domain", ""),
                source_id=str(d.get("id", "")),
                properties={
                    "date_created": d.get("date_created", ""),
                    "date_updated": d.get("date_updated", ""),
                    "country": d.get("whois_country", ""),
                },
                source="domainsdb",
            )
            for d in results
            if d.get("domain")
        ]

    async def get_domain_info(self, domain: str) -> dict[str, Any]:
        """Get detailed WHOIS info for a domain."""
        return await self.get(f"/domain/{domain}")

    async def get_reverse_whois(
        self, name: str | None = None, email: str | None = None
    ) -> list[str]:
        """Reverse WHOIS lookup."""
        params = {}
        if name:
            params["name"] = name
        if email:
            params[" registrant"] = email
        data = await self.get("/reverse-whois", params=params)
        return data.get("domains", [])
