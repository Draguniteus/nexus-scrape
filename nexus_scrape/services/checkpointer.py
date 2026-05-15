"""Checkpoint/resume support for long-running pivot investigations."""

from __future__ import annotations

import json
import logging
from typing import Any
from uuid import UUID

import redis as sync_redis

from nexus_scrape.core.config import get_settings
from nexus_scrape.models import SeedEntity

logger = logging.getLogger(__name__)

_redis: sync_redis.Redis | None = None
_redis_failed: bool = False


def _get_redis() -> sync_redis.Redis | None:
    global _redis, _redis_failed
    if _redis_failed:
        return None
    if _redis is None:
        try:
            settings = get_settings()
            _redis = sync_redis.from_url(settings.REDIS_URL, decode_responses=True)
            _redis.ping()  # Test connection
        except Exception as e:
            logger.debug(f"Redis not available ({e}), checkpointing disabled")
            _redis_failed = True
            return None
    return _redis


CHECKPOINT_PREFIX = "nexus:checkpoint:"


class CheckpointState:
    """Serialized BFS state for a pivot job — can be saved to and loaded from Redis."""

    def __init__(
        self,
        entities: list[dict[str, Any]] | None = None,
        relationships: list[dict[str, Any]] | None = None,
        processed_ids: list[str] | None = None,
        seen_names: list[str] | None = None,
        depth_reached: int = 0,
        nodes_discovered: int = 0,
        job_id: str | None = None,
        seed: dict[str, Any] | None = None,
        max_depth: int = 3,
        max_nodes: int = 500,
    ):
        self.job_id = job_id
        self.entities = entities or []
        self.relationships = relationships or []
        self.processed_ids = processed_ids or []
        self.seen_names = seen_names or []
        self.depth_reached = depth_reached
        self.nodes_discovered = nodes_discovered
        self.seed = seed
        self.max_depth = max_depth
        self.max_nodes = max_nodes

    def to_dict(self) -> dict[str, Any]:
        return {
            "entities": self.entities,
            "relationships": self.relationships,
            "processed_ids": self.processed_ids,
            "seen_names": self.seen_names,
            "depth_reached": self.depth_reached,
            "nodes_discovered": self.nodes_discovered,
            "job_id": self.job_id,
            "seed": self.seed,
            "max_depth": self.max_depth,
            "max_nodes": self.max_nodes,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CheckpointState":
        return cls(
            entities=d.get("entities", []),
            relationships=d.get("relationships", []),
            processed_ids=d.get("processed_ids", []),
            seen_names=d.get("seen_names", []),
            depth_reached=d.get("depth_reached", 0),
            nodes_discovered=d.get("nodes_discovered", 0),
            job_id=d.get("job_id"),
            seed=d.get("seed"),
            max_depth=d.get("max_depth", 3),
            max_nodes=d.get("max_nodes", 500),
        )


def save_checkpoint(job_id: UUID | str, state: CheckpointState) -> bool:
    """Serialize checkpoint state to Redis. Returns True on success."""
    try:
        r = _get_redis()
        if r is None:
            return False
        key = f"{CHECKPOINT_PREFIX}{job_id}"
        r.set(key, json.dumps(state.to_dict()))
        logger.debug(f"Checkpoint saved for job {job_id}")
        return True
    except Exception as e:
        logger.warning(f"Failed to save checkpoint for {job_id}: {e}")
        return False


def load_checkpoint(job_id: UUID | str) -> CheckpointState | None:
    """Load checkpoint state from Redis. Returns None if no checkpoint exists."""
    try:
        r = _get_redis()
        if r is None:
            return None
        key = f"{CHECKPOINT_PREFIX}{job_id}"
        data = r.get(key)
        if not data:
            return None
        return CheckpointState.from_dict(json.loads(data))
    except Exception as e:
        logger.warning(f"Failed to load checkpoint for {job_id}: {e}")
        return None


def delete_checkpoint(job_id: UUID | str) -> bool:
    """Delete checkpoint from Redis. Returns True on success."""
    try:
        r = _get_redis()
        if r is None:
            return False
        key = f"{CHECKPOINT_PREFIX}{job_id}"
        r.delete(key)
        logger.debug(f"Checkpoint deleted for job {job_id}")
        return True
    except Exception as e:
        logger.warning(f"Failed to delete checkpoint for {job_id}: {e}")
        return False


def checkpoint_exists(job_id: UUID | str) -> bool:
    """Check whether a checkpoint exists for the given job."""
    try:
        r = _get_redis()
        if r is None:
            return False
        key = f"{CHECKPOINT_PREFIX}{job_id}"
        return r.exists(key) > 0
    except Exception as e:
        logger.warning(f"Failed to check checkpoint existence for {job_id}: {e}")
        return False