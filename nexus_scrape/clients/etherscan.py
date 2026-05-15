"""Etherscan API client — Ethereum wallet tracking (free key: 5 req/sec, 3000/day)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import Entity, EntityStub, EntityType


class EtherscanClient(RateLimitedClient):
    """https://docs.etherscan.io — Ethereum/BSC/Arbitrum blockchain data."""

    BASE_URL = "https://api.etherscan.io/api"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=5, burst=5, key_prefix="etherscan")

    def _build_params(self) -> dict[str, str]:
        return {"apikey": self.api_key or "YourApiKeyToken"} if self.api_key else {}

    async def get_wallet_transactions(
        self, address: str, startblock: int = 0, endblock: int = 99999999, limit: int = 25
    ) -> list[dict[str, Any]]:
        """Get transactions for an Ethereum address."""
        data = await self.get("/", params={
            "module": "account",
            "action": "txlist",
            "address": address,
            "startblock": startblock,
            "endblock": endblock,
            "sort": "desc",
            "page": 1,
            "offset": limit,
        })
        return data.get("result", [])

    async def get_wallet_tokens(
        self, address: str, limit: int = 25
    ) -> list[dict[str, Any]]:
        """Get token holdings for an address."""
        data = await self.get("/", params={
            "module": "account",
            "action": "tokentx",
            "address": address,
            "sort": "desc",
            "page": 1,
            "offset": limit,
        })
        return data.get("result", [])

    async def get_top_token_holders(
        self, contract_address: str, limit: int = 25
    ) -> list[dict[str, Any]]:
        """Get top holders of an ERC-20 token."""
        data = await self.get("/", params={
            "module": "token",
            "action": "tokenholdercount",
            "contractaddress": contract_address,
        })
        # V2 endpoint for holder list
        data2 = await self.get("/", params={
            "module": "token",
            "action": "tokenholderlist",
            "contractaddress": contract_address,
            "page": 1,
            "offset": limit,
        })
        return data2.get("result", [])

    async def get_gas_price(self) -> dict[str, Any]:
        """Get current gas price."""
        data = await self.get("/", params={
            "module": "gastracker",
            "action": "gasoracle",
        })
        return data.get("result", {})

    async def get_address_name_tag(self, address: str) -> dict[str, Any]:
        """Get address labels/name tags."""
        data = await self.get("/", params={
            "module": "account",
            "action": "listlabel",
            "address": address,
        })
        return data.get("result", {})
