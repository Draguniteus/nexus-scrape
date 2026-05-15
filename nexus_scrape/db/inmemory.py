"""
In-memory Neo4j substitute for local development (no Docker required).
Stores all data in Python dicts — not persistent, wiped on exit.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from uuid import UUID

from nexus_scrape.models import Entity, Relationship

logger = logging.getLogger(__name__)


class InMemoryGraph:
    """Simple in-memory graph store — drop-in replacement for Neo4jPool."""

    def __init__(self):
        self._entities: dict[str, Entity] = {}
        self._relationships: list[Relationship] = []
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock(self, key: str) -> asyncio.Lock:
        if key not in self._locks:
            self._locks[key] = asyncio.Lock()
        return self._locks[key]

    async def upsert_entity(self, entity: Entity) -> None:
        import os
        if os.getenv("DEBUG_GRAPH"):
            print(f"[InMemoryGraph.upsert_entity] {entity.name} ({entity.type.value if hasattr(entity.type, 'value') else entity.type}), id={entity.id}")
        async with self._lock(str(entity.id)):
            self._entities[str(entity.id)] = entity
        if os.getenv("DEBUG_GRAPH"):
            print(f"  -> stored, total entities: {len(self._entities)}")

    async def upsert_relationship(self, rel: Relationship) -> None:
        self._relationships.append(rel)
        logger.debug(f"Stored relationship: {rel.relationship_type.value}")

    async def find_similar_entities(
        self, embedding: list[float], threshold: float = 0.80, limit: int = 25
    ) -> list[dict[str, Any]]:
        # In-memory: skip vector similarity (requires numpy)
        return []

    async def get_entity_by_id(self, entity_id: UUID) -> dict[str, Any] | None:
        e = self._entities.get(str(entity_id))
        return e.model_dump() if e else None

    async def get_entity_timeline(self, entity_id: UUID) -> list[dict[str, Any]]:
        return [
            {
                "entity": r.target_id,
                "relationship": r.relationship_type.value,
                "start_date": r.temporal.start_date if r.temporal else None,
                "end_date": r.temporal.end_date if r.temporal else None,
                "strength": r.strength,
                "evidence": r.evidence,
            }
            for r in self._relationships
            if str(r.source_id) == str(entity_id)
        ]

    async def get_entity_risk_path(
        self, entity_id: UUID, min_risk: float = 50.0
    ) -> list[dict[str, Any]]:
        return [
            {
                "path": str(r.source_id),
                "risk_score": self._entities.get(str(r.target_id)).risk_score
                if str(r.target_id) in self._entities
                else 0.0,
                "name": self._entities.get(str(r.target_id)).name
                if str(r.target_id) in self._entities
                else "",
            }
            for r in self._relationships
            if str(r.source_id) == str(entity_id)
        ]

    async def get_neighbors(
        self, entity_id: UUID, max_depth: int = 1, min_risk: float = 0.0
    ) -> list[dict[str, Any]]:
        """Simple in-memory neighbor lookup (depth=1 only, no recursion)."""
        results = []
        eid = str(entity_id)
        for r in self._relationships:
            if str(r.source_id) == eid:
                neighbor = self._entities.get(str(r.target_id))
                if neighbor and neighbor.risk_score >= min_risk:
                    results.append({
                        "name": neighbor.name,
                        "type": neighbor.type.value,
                        "risk_score": neighbor.risk_score,
                        "source": neighbor.source,
                    })
            if str(r.target_id) == eid:
                neighbor = self._entities.get(str(r.source_id))
                if neighbor and neighbor.risk_score >= min_risk:
                    results.append({
                        "name": neighbor.name,
                        "type": neighbor.type.value,
                        "risk_score": neighbor.risk_score,
                        "source": neighbor.source,
                    })
        return results

    async def read_query(self, cypher: str, params: dict[str, Any] | None = None) -> list[dict]:
        # Minimal stub — most queries go through the typed methods above
        return []

    async def write_query(self, cypher: str, params: dict[str, Any] | None = None) -> list[dict]:
        return []

    async def single(self, cypher: str, params: dict[str, Any] | None = None) -> dict | None:
        return None


# ─── Singleton ────────────────────────────────────────────────────────────────

_graph: InMemoryGraph | None = None


def get_inmemory_graph() -> InMemoryGraph:
    global _graph
    if _graph is None:
        _graph = InMemoryGraph()
    return _graph
