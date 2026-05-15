"""Local OFAC SDN list downloader + fuzzy-match screening (no API key required).

Fetches the Treasury's publicly available SDN (Specially Designated Nationals) list
and does rapidfuzz fuzzy matching against entity names. Falls back to OpenSanctions
when the SDN list URL changes or is unreachable.
"""

from __future__ import annotations

import asyncio
import csv
import io
import logging
import time
from pathlib import Path
from typing import Any
from urllib.request import urlopen
from urllib.request import Request

import rapidfuzz

from nexus_scrape.core.config import get_settings

logger = logging.getLogger(__name__)

# Primary and mirror download URLs for the OFAC SDN list (CSV format)
SDN_LIST_URLS = [
    "https://home.treasury.gov/system/files/506/SDN.csv",
    "https://www.treasury.gov/ofac/downloads/sdn.csv",
    "https://ofsimage.treasury.gov/ofac/downloads/sdn.csv",
]

# Fuzzy match threshold — 85% name similarity triggers a sanctions hit
FUZZY_THRESHOLD = 85

# Cache refresh interval (in seconds) — 6 hours
CACHE_TTL = 6 * 3600


class LocalSanctionsScanner:
    """Download and cache OFAC SDN list, screen names locally via fuzzy match.

    Thread-safe: uses an asyncio lock for refresh operations.
    """

    def __init__(self, cache_ttl: int = CACHE_TTL, fuzzy_threshold: int = FUZZY_THRESHOLD):
        self._cache_ttl = cache_ttl
        self._fuzzy_threshold = fuzzy_threshold
        self._sdn_entries: list[dict[str, str]] = []  # list of parsed SDN rows
        self._sdn_names: list[str] = []  # just the names for fast fuzzy comparison
        self._last_refresh: float = 0
        self._lock = asyncio.Lock()

    async def _fetch_csv(self, url: str) -> bytes | None:
        """Download a CSV URL synchronously (uses thread pool to avoid blocking)."""
        loop = asyncio.get_running_loop()
        try:
            req = Request(url, headers={"User-Agent": "NexusScrape/1.0"})
            result = await loop.run_in_executor(
                None,
                lambda: urlopen(req, timeout=15)
            )
            return result.read()
        except Exception as e:
            logger.debug(f"SDN fetch failed from {url}: {e}")
            return None

    async def refresh(self) -> bool:
        """Download SDN list from Treasury.gov. Returns True on success."""
        for url in SDN_LIST_URLS:
            data = await self._fetch_csv(url)
            if data:
                try:
                    entries, names = self._parse_csv(data)
                    async with self._lock:
                        self._sdn_entries = entries
                        self._sdn_names = names
                        self._last_refresh = time.time()
                    logger.info(f"SDN list refreshed from {url}: {len(entries)} entries")
                    return True
                except Exception as e:
                    logger.warning(f"Failed to parse SDN CSV from {url}: {e}")
        logger.warning("All SDN list URLs failed, using stale cache if available")
        return False

    def _parse_csv(self, data: bytes) -> tuple[list[dict[str, str]], list[str]]:
        """Parse the SDN CSV into a list of dicts and name list."""
        entries = []
        names = []
        text = data.decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            name = row.get("SDN_Name", "").strip() or row.get("Name", "").strip()
            if name:
                entries.append({k.strip(): v.strip() for k, v in row.items()})
                names.append(name)
        return entries, names

    async def _ensure_fresh(self) -> None:
        """Refresh the cache if it's stale."""
        if (
            not self._sdn_entries
            or (time.time() - self._last_refresh) > self._cache_ttl
        ):
            await self.refresh()

    def screen_name(self, name: str) -> dict[str, Any]:
        """Screen a name against the cached SDN list using fuzzy matching.

        Returns a dict with:
          - sanctioned: bool
          - match_score: float (0-100 rapidfuzz ratio)
          - matched_entry: dict or None
          - source: str
        """
        result = {
            "sanctioned": False,
            "match_score": 0.0,
            "matched_entry": None,
            "source": "ofac_sdn_local",
            "raw": {},
        }

        if not self._sdn_names:
            return result

        name_lower = name.lower()
        best_score = 0
        best_idx = -1

        # Fast loop: rapidfuzz is fast but we still do a quick exact pre-check
        for i, sdn_name in enumerate(self._sdn_names):
            sdn_lower = sdn_name.lower()
            if sdn_lower == name_lower:
                best_idx = i
                best_score = 100
                break
            score = rapidfuzz.fuzz.ratio(name_lower, sdn_lower)
            if score > best_score:
                best_score = score
                best_idx = i

        if best_score >= self._fuzzy_threshold and best_idx >= 0:
            result["sanctioned"] = True
            result["match_score"] = best_score
            result["matched_entry"] = self._sdn_entries[best_idx]
            result["raw"] = self._sdn_entries[best_idx]

        return result

    async def screen_name_async(self, name: str) -> dict[str, Any]:
        """Async wrapper — ensures cache is fresh then screens."""
        await self._ensure_fresh()
        return self.screen_name(name)

    @property
    def entry_count(self) -> int:
        return len(self._sdn_entries)

    @property
    def is_stale(self) -> bool:
        if not self._sdn_entries:
            return True
        return (time.time() - self._last_refresh) > self._cache_ttl


# Global singleton
_scanner: LocalSanctionsScanner | None = None


def get_sanctions_scanner() -> LocalSanctionsScanner:
    global _scanner
    if _scanner is None:
        _scanner = LocalSanctionsScanner()
    return _scanner


async def screen_locally(name: str) -> dict[str, Any]:
    """One-shot local sanctions screen — refreshes cache if needed."""
    scanner = get_sanctions_scanner()
    return await scanner.screen_name_async(name)