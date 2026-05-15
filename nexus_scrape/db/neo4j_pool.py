"""Neo4j async connection pool + transaction management."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from neo4j import AsyncGraphDatabase, AsyncSession, Transaction, RoutingControl
from neo4j.api import Address
from tenacity import retry, stop_after_attempt, wait_exponential

from nexus_scrape.core.config import get_settings

logger = logging.getLogger(__name__)


class Neo4jPool:
    """Async Neo4j connection pool with transaction helper."""

    def __init__(
        self,
        uri: str,
        auth: tuple[str, str],
        database: str = "neo4j",
        max_connection_pool_size: int = 50,
    ):
        self.driver = AsyncGraphDatabase.driver(
            uri,
            auth=auth,
            max_connection_pool_size=max_connection_pool_size,
            database=database,
        )
        self._database = database

    async def close(self) -> None:
        await self.driver.close()

    @asynccontextmanager
    async def session(self, **kwargs) -> AsyncIterator[AsyncSession]:
        """Context manager for a session. Session is always closed on exit."""
        session = self.driver.session(**kwargs)
        try:
            yield session
        finally:
            await session.close()

    @asynccontextmanager
    async def rw_transaction(self) -> AsyncIterator[Transaction]:
        """Context manager for a read-write transaction (auto-commits on success)."""
        async with self.session() as sess:
            async with sess.begin_transaction() as tx:
                try:
                    yield tx
                    await tx.commit()
                except Exception:
                    await tx.rollback()
                    raise

    async def read_query(
        self, cypher: str, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        async with self.session() as sess:
            result = await sess.run(cypher, params or {})
            records = await result.data()
            return records

    async def write_query(
        self, cypher: str, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        async with self.rw_transaction() as tx:
            result = await tx.run(cypher, params or {})
            return await result.data()

    async def single(
        self, cypher: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any] | None:
        async with self.session() as sess:
            result = await sess.run(cypher, params or {})
            record = await result.single()
            if not record:
                return None
            # If the query returns a single alias like "RETURN e", dict(record) == {e: {...}}
            # If it returns bare columns, dict(record) gives the columns directly.
            # Normalize: unwrap top-level single-key aliases (e.g. {e: Entity}) automatically.
            if len(record.keys()) == 1:
                return dict(record[next(iter(record.keys()))])
            return dict(record)


# ─────────────────────────────────────────────────────────────────────────────
# Singleton pool
# ─────────────────────────────────────────────────────────────────────────────

_pool: Neo4jPool | None = None


def get_neo4j_pool() -> Neo4jPool:
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = Neo4jPool(
            uri=settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
            database=settings.NEO4J_DATABASE,
        )
    return _pool


async def close_neo4j_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
