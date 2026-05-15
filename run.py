"""
Standalone launcher — runs Nexus Scrape with in-memory storage.
No Docker, Neo4j, or Redis required. Data is not persisted.
"""

from __future__ import annotations

import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main():
    import uvicorn
    from nexus_scrape.core.config import get_settings

    settings = get_settings()
    if settings.STORAGE_MODE.lower() == "neo4j":
        logger.warning(
            "STORAGE_MODE=neo4j requires Neo4j running. "
            "Falling back to in-memory mode."
        )

    logger.info("Starting Nexus Scrape API on http://localhost:8000")
    logger.info("Swagger UI: http://localhost:8000/docs")
    logger.info("Storage: in-memory (not persistent)")
    logger.info("")

    uvicorn.run(
        "nexus_scrape.api.app:create_app",
        factory=True,
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
