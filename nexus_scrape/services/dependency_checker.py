"""Dependency health checker — verifies API reachability at startup."""

from __future__ import annotations

import logging
from typing import Any

import requests

from nexus_scrape.core.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 5.0


def _check_endpoint(name: str, url: str, needs_key: bool = True, timeout: float = DEFAULT_TIMEOUT) -> dict[str, str]:
    """Ping a single endpoint and return status dict."""
    try:
        resp = requests.get(url, timeout=timeout)
        if resp.status_code == 401 or resp.status_code == 403:
            return {"client_name": name, "status": "no_key", "message": "API key missing or invalid"}
        if resp.status_code == 429:
            return {"client_name": name, "status": "rate_limited", "message": "Rate limited"}
        if resp.status_code >= 500:
            return {"client_name": name, "status": "error", "message": f"Server error {resp.status_code}"}
        return {"client_name": name, "status": "ok", "message": "Reachable"}
    except requests.exceptions.Timeout:
        return {"client_name": name, "status": "error", "message": "Connection timeout"}
    except requests.exceptions.ConnectionError:
        return {"client_name": name, "status": "error", "message": "Connection refused / host unreachable"}
    except Exception as e:
        return {"client_name": name, "status": "error", "message": str(e)}


def check_dependencies() -> dict[str, dict[str, str]]:
    """
    Probe every configured API client endpoint and return a status dict.

    Returns:
        {
            "client_name": {
                "status": "ok" | "no_key" | "rate_limited" | "error",
                "message": str
            },
            ...
        }
    """
    settings = get_settings()
    results: dict[str, dict[str, str]] = {}

    # ── OpenCorporates ────────────────────────────────────────────────────────
    if settings.OPENCORPORATES_API_KEY:
        results["opencorporates"] = _check_endpoint(
            "opencorporates",
            "https://api.opencorporates.com/v0.8/companies/search?q=test",
            needs_key=True,
        )
    else:
        results["opencorporates"] = {"status": "no_key", "message": "API key not configured"}

    # ── CourtListener ─────────────────────────────────────────────────────────
    if settings.COURTLISTENER_API_KEY:
        results["courtlistener"] = _check_endpoint(
            "courtlistener",
            f"https://www.courtlistener.com/api/rest/v4/search/?q=test&key={settings.COURTLISTENER_API_KEY}",
            needs_key=True,
        )
    else:
        results["courtlistener"] = {"status": "no_key", "message": "API key not configured"}

    # ── OpenSanctions ────────────────────────────────────────────────────────
    if settings.OPENSANCTIONS_API_KEY:
        results["opensanctions"] = _check_endpoint(
            "opensanctions",
            "https://api.opensanctions.org/v2/entities?scope=test",
            needs_key=True,
        )
    else:
        results["opensanctions"] = {"status": "no_key", "message": "API key not configured"}

    # ── FEC ───────────────────────────────────────────────────────────────────
    if settings.FEC_API_KEY:
        results["fec"] = _check_endpoint(
            "fec",
            f"https://api.open.fec.gov/v1/names/can/?q=test&api_key={settings.FEC_API_KEY}",
            needs_key=True,
        )
    else:
        results["fec"] = {"status": "no_key", "message": "API key not configured"}

    # ── Etherscan ─────────────────────────────────────────────────────────────
    if settings.ETHERSCAN_API_KEY:
        results["etherscan"] = _check_endpoint(
            "etherscan",
            f"https://api.etherscan.io/api?module=gastracker&action=gasoracle&apikey={settings.ETHERSCAN_API_KEY}",
            needs_key=True,
        )
    else:
        results["etherscan"] = {"status": "no_key", "message": "API key not configured"}

    # ── CoinGecko ─────────────────────────────────────────────────────────────
    if settings.COINGECKO_API_KEY:
        results["coingecko"] = _check_endpoint(
            "coingecko",
            f"https://api.coingecko.com/api/v3/ping?x_cg_demo_api_key={settings.COINGECKO_API_KEY}",
            needs_key=True,
        )
    else:
        results["coingecko"] = {"status": "no_key", "message": "API key not configured"}

    # ── VirusTotal ───────────────────────────────────────────────────────────
    if settings.VIRUSTOTAL_API_KEY:
        results["virustotal"] = _check_endpoint(
            "virustotal",
            f"https://www.virustotal.com/api/v3/ip_addresses/8.8.8.8?api_key={settings.VIRUSTOTAL_API_KEY}",
            needs_key=True,
        )
    else:
        results["virustotal"] = {"status": "no_key", "message": "API key not configured"}

    # ── AbuseIPDB ─────────────────────────────────────────────────────────────
    if settings.ABUSEIPDB_API_KEY:
        results["abuseipdb"] = _check_endpoint(
            "abuseipdb",
            f"https://api.abuseipdb.com/api/v2/check?ipAddress=8.8.8.8&maxAgeInDays=90&key={settings.ABUSEIPDB_API_KEY}",
            needs_key=True,
        )
    else:
        results["abuseipdb"] = {"status": "no_key", "message": "API key not configured"}

    # ── MiniMax LLM ───────────────────────────────────────────────────────────
    if settings.MINIMAX_API_KEY:
        results["minimax"] = _check_endpoint(
            "minimax",
            f"{settings.MINIMAX_BASE_URL}/embeddings?api_key={settings.MINIMAX_API_KEY}",
            needs_key=True,
        )
    else:
        results["minimax"] = {"status": "no_key", "message": "API key not configured"}

    # ── Anthropic ─────────────────────────────────────────────────────────────
    if settings.ANTHROPIC_API_KEY:
        results["anthropic"] = _check_endpoint(
            "anthropic",
            "https://api.anthropic.com/v1/models",
            needs_key=True,
        )
    else:
        results["anthropic"] = {"status": "no_key", "message": "API key not configured"}

    # ── Neo4j ──────────────────────────────────────────────────────────────────
    results["neo4j"] = _check_endpoint(
        "neo4j",
        settings.NEO4J_URI.replace("bolt://", "http://").replace(":7687", ":7474"),
        needs_key=False,
    )

    # ── Redis ─────────────────────────────────────────────────────────────────
    results["redis"] = _check_endpoint(
        "redis",
        settings.REDIS_URL.replace("redis://", "http://").replace(":6379", ":9121"),
        needs_key=False,
    )

    return results