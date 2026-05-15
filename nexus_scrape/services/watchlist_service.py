"""Watchlist service — track entities and get alerted on new sanctions/news hits."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime as dt
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from nexus_scrape.models import RiskSignal
from nexus_scrape.core.config import get_settings

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Watchlist Models
# ─────────────────────────────────────────────────────────────────────────────


class WatchlistEntry(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    name: str
    entity_type: str = "PERSON"  # PERSON, COMPANY, DOMAIN, EMAIL, etc.
    jurisdiction: str | None = None
    notes: str = ""
    tags: list[str] = Field(default_factory=list)
    risk_score: float = 0.0
    last_screened: dt | None = None
    last_news_check: dt | None = None
    created_at: dt = Field(default_factory=dt.utcnow)
    # Cached latest risk score result
    cached_risk_score: "RiskScore | None" = None
    # Cached latest news
    cached_news: list[dict[str, Any]] = Field(default_factory=list)
    # Alert configuration
    alert_on_sanctions: bool = True
    alert_on_news: bool = True
    alert_webhook_url: str | None = None


class RiskScore(BaseModel):
    """Inline risk score model for watchlist entries (avoids circular import)."""
    entity_id: UUID
    overall_score: float = Field(ge=0.0, le=100.0)
    confidence: float = Field(ge=0.0, le=1.0)
    factors: list[Any] = Field(default_factory=list)
    conflict_of_interest: bool = False
    conflict_details: str | None = None
    news_articles: list[dict[str, Any]] = Field(default_factory=list)
    calculated_at: dt = Field(default_factory=dt.utcnow)


# ─────────────────────────────────────────────────────────────────────────────
# WatchlistStore — persisted to disk as JSON
# ─────────────────────────────────────────────────────────────────────────────

import json
import os
from pathlib import Path


class WatchlistStore:
    """Simple JSON-file-backed watchlist store (survives restarts)."""

    def __init__(self, path: str | None = None):
        if path is None:
            settings = get_settings()
            base = Path(os.getenv("NEXUS_DATA", str(Path(__file__).parent.parent.parent)))
            path = base / "watchlist.json"
        self._path = Path(path)
        self._entries: dict[UUID, WatchlistEntry] = {}
        self._lock = asyncio.Lock()
        self._load()

    def _load(self) -> None:
        if self._path.exists():
            try:
                data = json.loads(self._path.read_text())
                self._entries = {UUID(k): WatchlistEntry(**v) for k, v in data.items()}
                logger.info(f"Loaded {len(self._entries)} watchlist entries")
            except Exception as e:
                logger.warning(f"Failed to load watchlist: {e}")

    async def save(self) -> None:
        async with self._lock:
            data = {str(k): v.model_dump(mode="json") for k, v in self._entries.items()}
            self._path.parent.mkdir(parents=True, exist_ok=True)
            # Run blocking file I/O in a thread pool to avoid blocking the event loop
            await asyncio.to_thread(self._path.write_text, json.dumps(data, indent=2, default=str))

    async def add(self, entry: WatchlistEntry) -> None:
        self._entries[entry.id] = entry
        await self.save()

    async def remove(self, entry_id: UUID) -> bool:
        if entry_id in self._entries:
            del self._entries[entry_id]
            await self.save()
            return True
        return False

    async def get(self, entry_id: UUID) -> WatchlistEntry | None:
        return self._entries.get(entry_id)

    async def list_all(self) -> list[WatchlistEntry]:
        return list(self._entries.values())

    async def update(self, entry: WatchlistEntry) -> None:
        self._entries[entry.id] = entry
        await self.save()

    async def find_by_name(self, name: str) -> WatchlistEntry | None:
        name_lower = name.lower()
        for entry in self._entries.values():
            if entry.name.lower() == name_lower:
                return entry
        return None