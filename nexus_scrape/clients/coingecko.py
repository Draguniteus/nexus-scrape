"""CoinGecko API client — crypto asset data (free key: 30 req/min, 10k/month)."""

from __future__ import annotations

from typing import Any

from nexus_scrape.clients.base import RateLimitedClient, RateLimitConfig
from nexus_scrape.models import Entity, EntityStub, EntityType


class CoinGeckoClient(RateLimitedClient):
    """https://www.coingecko.com/api — cryptocurrency prices, market data, on-chain."""

    BASE_URL = "https://api.coingecko.com/api/v3"
    AUTH_TYPE = "api_key"

    def __init__(self, api_key: str | None = None, **kwargs):
        super().__init__(api_key=api_key, **kwargs)

    def _rate_limit_config(self) -> RateLimitConfig:
        return RateLimitConfig(requests_per_second=30 / 60, burst=30, key_prefix="coingecko")

    def _build_params(self) -> dict[str, str]:
        return {"x_cg_demo_api_key": self.api_key} if self.api_key else {}

    async def search_coins(self, query: str) -> list[dict[str, Any]]:
        """Search for coins by name/symbol."""
        data = await self.get("/search", params={"query": query})
        return data.get("coins", [])[:25]

    async def get_coin_tickers(
        self, coin_id: str, exchange: str | None = None
    ) -> list[dict[str, Any]]:
        """Get tickers for a coin."""
        params = {"coin_id": coin_id}
        if exchange:
            params["exchange_id"] = exchange
        data = await self.get(f"/coins/{coin_id}/tickers", params=params)
        return data.get("tickers", [])[:50]

    async def get_market_data(
        self, coin_ids: list[str], currency: str = "usd"
    ) -> list[dict[str, Any]]:
        """Get market data for multiple coins."""
        data = await self.get(
            "/coins/markets",
            params={"vs_currency": currency, "ids": ",".join(coin_ids)},
        )
        return data

    async def get_dex_volume(self, chain: str = "ethereum") -> list[dict[str, Any]]:
        """Get DEX volume data."""
        data = await self.get("/exchanges/gainsDEX/volume_chart", params={"chain": chain})
        return data.get("volume", [])

    async def get_fear_greed_index(self) -> dict[str, Any]:
        """Get Fear & Greed index."""
        data = await self.get("/global")
        return data.get("data", {})

    async def get_trending(self) -> list[dict[str, Any]]:
        """Get trending coins."""
        data = await self.get("/search/trending")
        return data.get("coins", [])
