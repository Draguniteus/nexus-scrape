"""Castellum.AI + Dilisense API clients — free sanctions/PEP screening alternatives."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import EntityStub, EntityType


class CastellumClient(RateLimitedClient):
    """https://www.castellum.ai — free sanctions/PEP search."""

    BASE_URL = "https://api.castellum.ai/v1"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=60 / 60, burst=30, key_prefix="castellum")

    def _build_params(self) -> dict[str, str]:
        return {"api_key": self.api_key} if self.api_key else {}

    async def search_entity(self, name: str) -> list[dict[str, Any]]:
        """Search for sanctions/PEP matches."""
        data = await self.get("/search", params={"q": name})
        return data.get("matches", [])


class DilisenseClient(RateLimitedClient):
    """https://dilisense.com — free PEP + sanctions screening."""

    BASE_URL = "https://api.dilisense.com/v1"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=60 / 60, burst=30, key_prefix="dilisense")

    def _build_params(self) -> dict[str, str]:
        return {"key": self.api_key} if self.api_key else {}

    async def screen_name(self, name: str) -> dict[str, Any]:
        """Screen a name against PEP/sanctions lists."""
        return await self.get("/screen", params={"name": name})
