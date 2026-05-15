"""Cypher query helpers for Neo4j operations."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from nexus_scrape.db import get_graph
from nexus_scrape.models import Entity, Relationship

logger = logging.getLogger(__name__)


async def upsert_entity(entity: Entity) -> None:
    """Idempotent entity upsert — delegates to the active storage backend."""
    pool = get_graph()
    await pool.upsert_entity(entity)


async def upsert_relationship(rel: Relationship) -> None:
    """Idempotent relationship upsert — delegates to the active storage backend."""
    pool = get_graph()
    await pool.upsert_relationship(rel)


async def find_similar_entities(
    embedding: list[float],
    threshold: float = 0.80,
    limit: int = 25,
) -> list[dict[str, Any]]:
    """Cosine similarity search using APOC (fallback when vector index unavailable)."""
    pool = get_graph()

    cypher = """
    WITH $embedding AS target
    MATCH (e:Entity)
    WHERE e.embedding IS NOT NULL
    WITH e, apoc.algo.cosineSimilarity(e.embedding, target) AS sim
    WHERE sim >= $threshold
    RETURN e.id AS id, e.name AS name, e.type AS type, sim
    ORDER BY sim DESC
    LIMIT $limit
    """

    return await pool.read_query(
        cypher,
        {"embedding": embedding, "threshold": threshold, "limit": limit},
    )


async def get_entity_by_id(entity_id: UUID) -> dict[str, Any] | None:
    """Fetch a single entity by UUID."""
    pool = get_graph()
    cypher = "MATCH (e:Entity {id: $id}) RETURN e"
    result = await pool.single(cypher, {"id": str(entity_id)})
    return result


async def get_entity_timeline(
    entity_id: UUID,
) -> list[dict[str, Any]]:
    """Fetch temporal relationships for an entity."""
    pool = get_graph()
    cypher = """
    MATCH (e:Entity {id: $entity_id})-[r]-(other)
    WHERE r.start_date IS NOT NULL
    RETURN other.name AS entity,
           type(r) AS relationship,
           r.start_date AS start_date,
           r.end_date AS end_date,
           r.strength AS strength,
           r.evidence AS evidence
    ORDER BY r.start_date
    """
    return await pool.read_query(cypher, {"entity_id": str(entity_id)})


async def get_entity_risk_path(
    entity_id: UUID,
    min_risk: float = 50.0,
) -> list[dict[str, Any]]:
    """Fetch risk-connected subgraph."""
    pool = get_graph()
    cypher = """
    MATCH (e:Entity {id: $entity_id})
    MATCH path = (e)-[*1..2]-(connected)
    WHERE connected.risk_score >= $min_risk
    RETURN path, connected.risk_score AS risk_score, connected.name AS name
    LIMIT 100
    """
    return await pool.read_query(
        cypher, {"entity_id": str(entity_id), "min_risk": min_risk}
    )


async def check_sanctions_match(
    name: str,
) -> list[dict[str, Any]]:
    """Quick fuzzy match check for existing sanctions entities."""
    pool = get_graph()
    cypher = """
    MATCH (e:Entity)
    WHERE e.sanctions_flag = true
      AND toLower(e.name) CONTAINS toLower($name)
    RETURN e.id AS id, e.name AS name, e.risk_score AS risk_score
    LIMIT 10
    """
    return await pool.read_query(cypher, {"name": name})