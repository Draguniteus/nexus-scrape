"""WebSocket connection manager for real-time graph streaming."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect

from nexus_scrape.models import WSGraphEvent, WSEventType

logger = logging.getLogger(__name__)


class WSConnection:
    """Holds a WebSocket connection + job subscription."""

    def __init__(self, websocket: WebSocket, job_id: UUID):
        self.websocket = websocket
        self.job_id = job_id
        self._queue: asyncio.Queue[WSGraphEvent] = asyncio.Queue()
        self._task: asyncio.Task | None = None
        self._closed = False

    async def start(self) -> None:
        """Start background broadcaster task."""
        self._task = asyncio.create_task(self._broadcaster())

    async def _broadcaster(self) -> None:
        """Consume the queue and send events to the WebSocket."""
        while not self._closed:
            event: WSGraphEvent = await self._queue.get()
            try:
                await self.websocket.send_json(event.model_dump(mode="json"))
            except Exception as e:
                logger.warning(f"Broadcast error to {self.job_id}: {e}")
                break

    async def enqueue(self, event: WSGraphEvent) -> None:
        if self._closed:
            return
        await self._queue.put(event)

    async def close(self) -> None:
        self._closed = True
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass


class WebSocketManager:
    """Manages WebSocket connections per pivot job."""

    def __init__(self):
        # job_id → WSConnection
        self._connections: dict[UUID, WSConnection] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, job_id: UUID) -> WSConnection:
        await websocket.accept()
        conn = WSConnection(websocket, job_id)
        await conn.start()
        async with self._lock:
            self._connections[job_id] = conn
        logger.info(f"WS connected for job {job_id}")
        return conn

    async def disconnect(self, job_id: UUID) -> None:
        async with self._lock:
            conn = self._connections.pop(job_id, None)
        if conn:
            await conn.close()
            logger.info(f"WS disconnected for job {job_id}")

    async def broadcast(self, job_id: UUID, event: WSGraphEvent) -> None:
        """Send an event to all connections subscribed to a job."""
        async with self._lock:
            conn = self._connections.get(job_id)
        if conn:
            await conn.enqueue(event)

    async def broadcast_all(self, event: WSGraphEvent) -> None:
        """Broadcast to all connected clients."""
        async with self._lock:
            connections = list(self._connections.values())
        for conn in connections:
            try:
                await conn.enqueue(event)
            except Exception:
                pass


# ─── Singleton ────────────────────────────────────────────────────────────────

_ws_manager: WebSocketManager | None = None


def get_ws_manager() -> WebSocketManager:
    global _ws_manager
    if _ws_manager is None:
        _ws_manager = WebSocketManager()
    return _ws_manager
