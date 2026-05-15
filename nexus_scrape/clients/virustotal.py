"""VirusTotal API client — file/URL/domain/IP reputation (free key: 500/month)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import EntityStub, EntityType


class VirusTotalClient(RateLimitedClient):
    """https://developers.virustotal.com/reference — malware scanning and reputation."""

    BASE_URL = "https://www.virustotal.com/api/v3"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=4 / 60, burst=4, key_prefix="virustotal")

    def _build_headers(self) -> dict[str, str]:
        return {"x-apikey": self.api_key or ""} if self.api_key else {}

    async def get_url_report(self, url: str) -> dict[str, Any]:
        """Get report for a URL."""
        # URL encode first
        encoded = url.replace("/", "%2F")
        return await self.get(f"/urls/{encoded}")

    async def get_ip_report(self, ip_address: str) -> dict[str, Any]:
        """Get reputation report for an IP."""
        return await self.get(f"/ip_addresses/{ip_address}")

    async def get_domain_report(self, domain: str) -> dict[str, Any]:
        """Get reputation report for a domain."""
        return await self.get(f"/domains/{domain}")

    async def get_file_report(self, file_hash: str) -> dict[str, Any]:
        """Get report for a file by hash."""
        return await self.get(f"/files/{file_hash}")

    async def get_resolutions(self, domain: str) -> list[dict[str, Any]]:
        """Get IP resolutions for a domain (historical DNS)."""
        data = await self.get(f"/domains/{domain}/resolutions")
        return data.get("data", [])
