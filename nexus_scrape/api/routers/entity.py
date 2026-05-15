"""Entity lookup endpoints."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException

from nexus_scrape.db import get_graph
from nexus_scrape.db.cypher_queries import (
    get_entity_by_id,
    get_entity_timeline,
    get_entity_risk_path,
)
from nexus_scrape.models import Entity

router = APIRouter(prefix="/entity", tags=["entity"])


@router.get("/{entity_id}")
async def get_entity(entity_id: UUID) -> dict[str, Any]:
    """Get entity details by ID."""
    result = await get_entity_by_id(entity_id)
    if not result:
        raise HTTPException(status_code=404, detail="Entity not found")
    return result


@router.get("/{entity_id}/timeline")
async def get_timeline(entity_id: UUID) -> list[dict[str, Any]]:
    """Get temporal relationship timeline for an entity."""
    timeline = await get_entity_timeline(entity_id)
    return timeline


@router.get("/{entity_id}/risk")
async def get_risk(entity_id: UUID) -> dict[str, Any]:
    """Get risk-connected subgraph for an entity."""
    path = await get_entity_risk_path(entity_id)
    return {"risk_path": path}


@router.get("/{entity_id}/neighbors")
async def get_neighbors(
    entity_id: UUID,
    max_depth: int = 1,
    min_risk: float | None = None,
) -> list[dict[str, Any]]:
    """Get neighboring entities."""
    pool = get_graph()

    # In-memory mode: use the built-in neighbor method
    if hasattr(pool, "get_neighbors"):
        return await pool.get_neighbors(entity_id, max_depth, min_risk or 0)

    # Neo4j mode: run the Cypher query
    cypher = """
    MATCH (e:Entity {id: $entity_id})-[*1..$max_depth]-(neighbor)
    """
    if min_risk is not None:
        cypher += " WHERE neighbor.risk_score >= $min_risk"
    cypher += " RETURN neighbor LIMIT 100"

    return await pool.read_query(cypher, {
        "entity_id": str(entity_id),
        "max_depth": max_depth,
        "min_risk": min_risk or 0,
    })
