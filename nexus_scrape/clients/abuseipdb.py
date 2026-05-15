"""AbuseIPDB API client — IP reputation (free key: 1000 checks/day)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import Entity, EntityStub, EntityType


class AbuseIPDBClient(RateLimitedClient):
    """https://www.abuseipdb.com/api — IP reputation and abuse confidence scoring."""

    BASE_URL = "https://api.abuseipdb.com/api/v2"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=1000 / 86400, burst=50, key_prefix="abuseipdb")

    def _build_headers(self) -> dict[str, str]:
        return {"Key": self.api_key or "", "Accept": "application/json"} if self.api_key else {"Accept": "application/json"}

    async def check_ip(self, ip_address: str) -> dict[str, Any]:
        """Check an IP address for abuse history."""
        data = await self.get(
            "/check",
            params={"ipAddress": ip_address, "maxAgeInDays": 365, "verbose": ""},
        )
        return data.get("data", {})

    async def report_ip(
        self, ip_address: str, categories: str, comment: str = ""
    ) -> dict[str, Any]:
        """Report an IP as an abuser."""
        data = await self.post(
            "/report",
            json={
                "ip": ip_address,
                "categories": categories,
                "comment": comment,
            },
        )
        return data

    async def get_blacklist(
        self, confidence_minimum: int = 50, limit: int = 1000
    ) -> list[str]:
        """Get IP blacklist with confidence filtering."""
        data = await self.get(
            "/blacklist",
            params={"confidenceMinimum": confidence_minimum, "pageSize": limit},
        )
        return [entry.get("ipAddress", "") for entry in data.get("data", []) if entry.get("ipAddress")]
