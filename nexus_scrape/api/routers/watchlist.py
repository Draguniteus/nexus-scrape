"""Watchlist endpoints — add, remove, list, and screen entities on your watchlist."""

from __future__ import annotations

import logging
from datetime import datetime as dt
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from nexus_scrape.models import SeedCompany, SeedPerson, SeedEmail, SeedDomain, SeedCryptoWallet
from nexus_scrape.services.watchlist_service import WatchlistEntry, WatchlistStore
from nexus_scrape.services.risk_engine import RiskEngine
from nexus_scrape.clients.opensanctions import OpenSanctionsClient
from nexus_scrape.services.news_service import NewsService
from nexus_scrape.core.config import get_settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/watchlist", tags=["watchlist"])

_store: WatchlistStore | None = None
_engine: RiskEngine | None = None


def _get_store() -> WatchlistStore:
    global _store
    if _store is None:
        _store = WatchlistStore()
    return _store


def _get_engine() -> RiskEngine:
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = RiskEngine(
            opensanctions_client=OpenSanctionsClient(api_key=settings.OPENSANCTIONS_API_KEY),
            news_service=NewsService(),
        )
    return _engine


# ─── Request/Response Models ───────────────────────────────────────────────────


class WatchlistAddRequest(BaseModel):
    name: str
    entity_type: str = "PERSON"
    jurisdiction: str | None = None
    notes: str = ""
    tags: list[str] = []
    alert_on_sanctions: bool = True
    alert_on_news: bool = True
    alert_webhook_url: str | None = None


class WatchlistAddResponse(BaseModel):
    entry: WatchlistEntry
    message: str


# ─── Endpoints ────────────────────────────────────────────────────────────────


@router.post("", response_model=WatchlistAddResponse)
async def watchlist_add(req: WatchlistAddRequest) -> WatchlistAddResponse:
    """Add an entity to the watchlist and immediately screen it."""
    store = _get_store()
    engine = _get_engine()

    # Check if already on watchlist
    existing = await store.find_by_name(req.name)
    if existing:
        raise HTTPException(status_code=409, detail=f"{req.name} is already on the watchlist")

    entry = WatchlistEntry(
        name=req.name,
        entity_type=req.entity_type,
        jurisdiction=req.jurisdiction,
        notes=req.notes,
        tags=req.tags,
        alert_on_sanctions=req.alert_on_sanctions,
        alert_on_news=req.alert_on_news,
        alert_webhook_url=req.alert_webhook_url,
    )

    # Immediately screen for risk + news
    from nexus_scrape.models import Entity, EntityType
    from uuid import uuid4

    try:
        entity = Entity(
            id=uuid4(),
            type=EntityType(req.entity_type) if req.entity_type in ("PERSON", "COMPANY") else EntityType.PERSON,
            name=req.name,
            confidence=0.8,
        )
        risk = await engine.score_entity(entity)
        entry.risk_score = risk.overall_score
        entry.cached_risk_score = risk
        entry.cached_news = risk.news_articles
        entry.last_screened = dt.utcnow()
        entry.last_news_check = dt.utcnow()
    except Exception as e:
        logger.warning(f"Initial screening failed for {req.name}: {e}")

    await store.add(entry)

    return WatchlistAddResponse(
        entry=entry,
        message=f"{req.name} added to watchlist with risk score {entry.risk_score}",
    )


@router.get("")
async def watchlist_list() -> list[WatchlistEntry]:
    """List all watchlist entries."""
    store = _get_store()
    return await store.list_all()


@router.get("/{entry_id}")
async def watchlist_get(entry_id: UUID) -> WatchlistEntry:
    """Get a specific watchlist entry with full details."""
    store = _get_store()
    entry = await store.get(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Watchlist entry not found")
    return entry


@router.delete("/{entry_id}")
async def watchlist_remove(entry_id: UUID) -> dict[str, str]:
    """Remove an entity from the watchlist."""
    store = _get_store()
    removed = await store.remove(entry_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Watchlist entry not found")
    return {"message": "Entry removed from watchlist"}


@router.post("/{entry_id}/rescreen")
async def watchlist_rescreen(entry_id: UUID) -> WatchlistEntry:
    """Re-screen a watchlist entity for updated risk score and news."""
    store = _get_store()
    engine = _get_engine()
    entry = await store.get(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Watchlist entry not found")

    from nexus_scrape.models import Entity, EntityType
    from uuid import uuid4

    try:
        entity = Entity(
            id=uuid4(),
            type=EntityType(entry.entity_type) if entry.entity_type in ("PERSON", "COMPANY") else EntityType.PERSON,
            name=entry.name,
            confidence=0.8,
        )
        risk = await engine.score_entity(entity)
        old_score = entry.risk_score
        entry.risk_score = risk.overall_score
        entry.cached_risk_score = risk
        entry.cached_news = risk.news_articles
        entry.last_screened = dt.utcnow()
        entry.last_news_check = dt.utcnow()
        await store.update(entry)

        logger.info(f"Rescreened {entry.name}: {old_score} -> {risk.overall_score}")
    except Exception as e:
        logger.error(f"Rescreening failed for {entry.name}: {e}")
        raise HTTPException(status_code=500, detail=f"Rescreening failed: {e}")

    return entry


@router.post("/{entry_id}/rescreen/all")
async def watchlist_rescreen_all() -> dict[str, Any]:
    """Rescreen all watchlist entries. Returns summary of changes."""
    store = _get_store()
    engine = _get_engine()
    entries = await store.list_all()

    changed = []
    for entry in entries:
        from nexus_scrape.models import Entity, EntityType
        from uuid import uuid4

        try:
            entity = Entity(
                id=uuid4(),
                type=EntityType(entry.entity_type) if entry.entity_type in ("PERSON", "COMPANY") else EntityType.PERSON,
                name=entry.name,
                confidence=0.8,
            )
            risk = await engine.score_entity(entity)
            old_score = entry.risk_score
            entry.risk_score = risk.overall_score
            entry.cached_risk_score = risk
            entry.cached_news = risk.news_articles
            entry.last_screened = dt.utcnow()
            entry.last_news_check = dt.utcnow()
            await store.update(entry)

            if risk.overall_score != old_score:
                changed.append({
                    "name": entry.name,
                    "old_score": old_score,
                    "new_score": risk.overall_score,
                    "signals": [f.signal.value for f in risk.factors],
                    "news_count": len(risk.news_articles),
                })
        except Exception as e:
            logger.warning(f"Rescreening failed for {entry.name}: {e}")

    return {
        "total": len(entries),
        "changed": changed,
        "changed_count": len(changed),
    }