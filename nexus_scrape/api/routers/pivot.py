"""Pivot job endpoints — start, status, WebSocket stream."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime as dt
from typing import Any
from uuid import UUID

from fastapi import APIRouter, WebSocket, HTTPException
from pydantic import BaseModel

from nexus_scrape.api.websocket_manager import get_ws_manager
from nexus_scrape.core.config import get_settings
from nexus_scrape.core import metrics as _metrics
from nexus_scrape.models import (
    JobStatus,
    PivotJob,
    SeedEntity,
    SeedCompany,
    SeedPerson,
    SeedEmail,
    SeedDomain,
    SeedCryptoWallet,
    WSEventType,
    WSGraphEvent,
)
from nexus_scrape.orchestrator import PivotOrchestrator
from nexus_scrape.db import get_graph
from nexus_scrape.services.checkpointer import load_checkpoint, delete_checkpoint, checkpoint_exists

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/pivot", tags=["pivot"])

_jobs: dict[UUID, PivotJob] = {}
_jobs_lock = asyncio.Lock()


class PivotStartRequest(BaseModel):
    seed: SeedEntity
    max_depth: int = 3
    max_nodes: int = 500


class PivotStartResponse(BaseModel):
    job_id: UUID
    status: JobStatus
    message: str


@router.post("/start", response_model=PivotStartResponse)
async def pivot_start(req: PivotStartRequest) -> PivotStartResponse:
    settings = get_settings()
    job = PivotJob(seed=req.seed, max_depth=req.max_depth, max_nodes=req.max_nodes, status=JobStatus.PENDING)
    async with _jobs_lock:
        _jobs[job.id] = job

    _metrics.nexus_jobs_total.labels(status="pending").inc()
    asyncio.create_task(_run_pivot(job.id, req, settings))

    return PivotStartResponse(
        job_id=job.id,
        status=job.status,
        message=f"Pivot started. Track at /pivot/{job.id}/status or ws://host/pivot/ws/graph/{job.id}",
    )


@router.get("/{job_id}/status")
async def pivot_status(job_id: UUID) -> dict[str, Any]:
    async with _jobs_lock:
        job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": job.id,
        "status": job.status.value,
        "nodes_discovered": job.nodes_discovered,
        "relationships_discovered": job.relationships_discovered,
        "errors": job.errors,
        "created_at": job.created_at.isoformat(),
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


@router.post("/{job_id}/cancel")
async def pivot_cancel(job_id: UUID) -> dict[str, Any]:
    """Stop a running pivot job and mark it as CANCELLED."""
    async with _jobs_lock:
        job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status not in (JobStatus.PENDING, JobStatus.RUNNING):
        raise HTTPException(status_code=400, detail=f"Cannot cancel job in {job.status.value} state")

    job.status = JobStatus.CANCELLED
    job.completed_at = dt.utcnow()
    _metrics.nexus_jobs_total.labels(status="cancelled").inc()
    delete_checkpoint(job_id)
    return {"job_id": str(job_id), "status": "CANCELLED", "message": "Job cancellation requested"}


@router.post("/{job_id}/resume")
async def pivot_resume(job_id: UUID) -> PivotStartResponse:
    """Resume a cancelled/stopped pivot job from its last checkpoint."""
    if not checkpoint_exists(job_id):
        raise HTTPException(status_code=404, detail=f"No checkpoint found for job {job_id}")

    ckpt = load_checkpoint(job_id)
    if not ckpt:
        raise HTTPException(status_code=404, detail=f"Checkpoint data corrupt for job {job_id}")

    seed_data = ckpt.seed or {}
    seed_type = seed_data.get("type", "COMPANY")
    seed_name = seed_data.get("name", "")
    if not seed_name:
        raise HTTPException(status_code=400, detail="Checkpoint seed data is missing 'name'")

    if seed_type == "COMPANY":
        seed = SeedCompany(name=seed_name, jurisdiction=seed_data.get("jurisdiction"))
    elif seed_type == "PERSON":
        seed = SeedPerson(name=seed_name, country=seed_data.get("country"))
    elif seed_type == "EMAIL":
        seed = SeedEmail(email=seed_name)
    elif seed_type == "DOMAIN":
        seed = SeedDomain(domain=seed_name)
    elif seed_type == "CRYPTO_WALLET":
        seed = SeedCryptoWallet(address=seed_name)
    else:
        seed = SeedCompany(name=seed_name)

    max_depth = ckpt.max_depth or 3
    max_nodes = ckpt.max_nodes or 500

    job = PivotJob(
        id=job_id,
        seed=seed,
        max_depth=max_depth,
        max_nodes=max_nodes,
        status=JobStatus.PENDING,
    )
    async with _jobs_lock:
        _jobs[job.id] = job

    _metrics.nexus_jobs_total.labels(status="resumed").inc()
    asyncio.create_task(
        _run_pivot(job.id, PivotStartRequest(seed=seed, max_depth=max_depth, max_nodes=max_nodes), get_settings())
    )

    return PivotStartResponse(
        job_id=job.id,
        status=job.status,
        message=f"Pivot resumed from checkpoint. {ckpt.nodes_discovered} nodes previously discovered.",
    )


@router.get("/{job_id}/checkpoint")
async def pivot_checkpoint_status(job_id: UUID) -> dict[str, Any]:
    """Return checkpoint metadata if a checkpoint exists for this job."""
    if not checkpoint_exists(job_id):
        return {"exists": False, "job_id": str(job_id)}
    ckpt = load_checkpoint(job_id)
    if not ckpt:
        return {"exists": False, "job_id": str(job_id)}
    return {
        "exists": True,
        "job_id": str(job_id),
        "nodes_discovered": ckpt.nodes_discovered,
        "depth_reached": ckpt.depth_reached,
        "entities_in_queue": len(ckpt.entities),
        "processed_ids_count": len(ckpt.processed_ids),
    }


@router.get("/{job_id}/graph")
async def pivot_graph(job_id: UUID) -> dict[str, Any]:
    pool = get_graph()
    async with _jobs_lock:
        job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != JobStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Job not yet completed")

    # In-memory mode: return all stored entities for this job_id
    if hasattr(pool, '_entities'):
        nodes = [e.model_dump() for e in pool._entities.values()]
        return {"nodes": nodes, "job_id": str(job_id)}

    nodes = await pool.read_query(
        "MATCH (e:Entity) WHERE e.job_id = $job_id RETURN e",
        {"job_id": str(job_id)},
    )
    return {"nodes": nodes, "job_id": str(job_id)}


@router.websocket("/ws/graph/{job_id}")
async def ws_graph(websocket: WebSocket, job_id: UUID):
    """WebSocket stream for real-time graph updates. Connect to ws://host/pivot/ws/graph/{job_id}"""
    manager = get_ws_manager()
    conn = await manager.connect(websocket, job_id)

    async with _jobs_lock:
        job = _jobs.get(job_id)

    if job and job.status == JobStatus.RUNNING:
        await manager.broadcast(job_id, WSGraphEvent(
            event=WSEventType.PIVOT_STARTED,
            job_id=job_id,
            payload={"seed": job.seed.model_dump() if hasattr(job.seed, "model_dump") else {}},
        ))

    try:
        while True:
            await asyncio.sleep(0)
    except Exception:
        await manager.disconnect(job_id)


async def _run_pivot(job_id: UUID, req: PivotStartRequest, settings) -> None:
    ws_manager = get_ws_manager()

    async def ws_emitter(event: WSGraphEvent) -> None:
        await ws_manager.broadcast(job_id, event)

    orchestrator = PivotOrchestrator(settings=settings, ws_emitter=ws_emitter)

    async with _jobs_lock:
        job = _jobs[job_id]
        job.status = JobStatus.RUNNING
        job.started_at = dt.utcnow()

    _metrics.nexus_jobs_total.labels(status="running").inc()

    try:
        update = await orchestrator.pivot(seed=req.seed, max_depth=req.max_depth, max_nodes=req.max_nodes)
        async with _jobs_lock:
            job = _jobs[job_id]
            job.status = JobStatus.COMPLETED
            job.nodes_discovered = update.total_nodes
            job.relationships_discovered = update.total_relationships
            job.completed_at = dt.utcnow()

        _metrics.nexus_jobs_total.labels(status="completed").inc()
        await ws_manager.broadcast(job_id, WSGraphEvent(
            event=WSEventType.PIVOT_COMPLETED,
            job_id=job_id,
            payload={"total_nodes": update.total_nodes, "total_relationships": update.total_relationships, "depth_reached": update.depth_reached},
        ))
    except Exception as e:
        logger.error(f"Pivot job {job_id} failed: {e}")
        async with _jobs_lock:
            job = _jobs[job_id]
            job.status = JobStatus.FAILED
            job.errors.append(str(e))
            job.completed_at = dt.utcnow()

        _metrics.nexus_jobs_total.labels(status="failed").inc()
        await ws_manager.broadcast(job_id, WSGraphEvent(
            event=WSEventType.PIVOT_FAILED,
            job_id=job_id,
            payload={"error": str(e)},
        ))
