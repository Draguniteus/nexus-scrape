"""
DB abstraction — returns the correct storage backend based on STORAGE_MODE.
"MEMORY" → in-memory dict (no external deps)
"NEO4J"  → real Neo4j (Docker or local install)
"""

from __future__ import annotations

from nexus_scrape.core.config import get_settings
from nexus_scrape.db.inmemory import InMemoryGraph, get_inmemory_graph

_graph = None


def get_graph() -> InMemoryGraph:
    """Return the configured graph backend (singleton)."""
    global _graph
    if _graph is None:
        settings = get_settings()
        if settings.STORAGE_MODE.lower() == "neo4j":
            from nexus_scrape.db.neo4j_pool import get_neo4j_pool
            return get_neo4j_pool()
        else:
            _graph = get_inmemory_graph()
    return _graph
