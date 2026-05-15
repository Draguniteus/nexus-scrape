"""RQ worker tasks for background pivot jobs."""

from __future__ import annotations

import asyncio
import logging
from uuid import UUID

import redis
import rq
from rq import Queue

from nexus_scrape.core.config import get_settings
from nexus_scrape.core import metrics as _metrics
from nexus_scrape.models import SeedEntity
from nexus_scrape.orchestrator import PivotOrchestrator

logger = logging.getLogger(__name__)


def get_redis_conn() -> redis.Redis:
    """Synchronous Redis connection for RQ (RQ requires sync Redis)."""
    settings = get_settings()
    return redis.from_url(settings.REDIS_URL, decode_responses=True)


def get_queue() -> Queue:
    settings = get_settings()
    conn = get_redis_conn()
    return Queue(settings.RQQueue_NAME, connection=conn)


def enqueue_pivot(
    seed: SeedEntity,
    max_depth: int = 3,
    max_nodes: int = 500,
) -> UUID:
    """Enqueue a pivot job to the RQ worker queue (synchronous)."""
    queue = get_queue()
    job = queue.enqueue(
        "nexus_scrape.worker.tasks.run_pivot_job",
        seed=seed.model_dump(),
        max_depth=max_depth,
        max_nodes=max_nodes,
        job_timeout="30m",
    )
    logger.info(f"Enqueued pivot job {job.id}")
    return job.id


def run_pivot_job(seed: dict, max_depth: int, max_nodes: int) -> dict:
    """Synchronous RQ task wrapper — runs the async orchestrator in an event loop.

    Note: RQ workers run synchronously. We create a new event loop per job.
    For production, consider Celery with async support.
    """
    settings = get_settings()

    # Reconstruct the appropriate SeedEntity subtype
    seed_type = seed.get("type")
    if seed_type == "COMPANY":
        from nexus_scrape.models import SeedCompany
        s = SeedCompany(**seed)
    elif seed_type == "PERSON":
        from nexus_scrape.models import SeedPerson
        s = SeedPerson(**seed)
    elif seed_type == "EMAIL":
        from nexus_scrape.models import SeedEmail
        s = SeedEmail(**seed)
    elif seed_type == "DOMAIN":
        from nexus_scrape.models import SeedDomain
        s = SeedDomain(**seed)
    elif seed_type == "CRYPTO_WALLET":
        from nexus_scrape.models import SeedCryptoWallet
        s = SeedCryptoWallet(**seed)
    else:
        from nexus_scrape.models import SeedDocumentHash
        s = SeedDocumentHash(**seed)

    async def _inner() -> dict:
        orchestrator = PivotOrchestrator(settings=settings)
        result = await orchestrator.pivot(seed=s, max_depth=max_depth, max_nodes=max_nodes)
        return result.model_dump()

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_inner())
    except Exception:
        _metrics.nexus_jobs_total.labels(status="failed").inc()
        raise
    finally:
        loop.close()
        _metrics.nexus_jobs_total.labels(status="completed").inc()
