"""FastAPI application."""

from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from nexus_scrape.api.routers import entity, pivot, report, watchlist
from nexus_scrape.api.metrics_router import router as metrics_router
from nexus_scrape.core import metrics as _metrics

logger = logging.getLogger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware that records API request duration per route."""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        method = request.method
        t0 = time.monotonic()
        response = await call_next(request)
        elapsed = time.monotonic() - t0
        # Skip metrics endpoint itself to avoid recursion
        if not path.startswith("/metrics"):
            _metrics.nexus_api_request_duration_seconds.labels(
                endpoint=path,
                method=method,
            ).observe(elapsed)
        return response


def create_app() -> FastAPI:
    app = FastAPI(
        title="Nexus Scrape",
        description="Autonomous recursive OSINT intelligence platform",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(RequestLoggingMiddleware)

    app.include_router(pivot.router)
    app.include_router(entity.router)
    app.include_router(report.router)
    app.include_router(watchlist.router)
    app.include_router(metrics_router)

    @app.get("/health")
    async def health():
        return {"status": "ok", "service": "nexus-scrape"}

    return app
