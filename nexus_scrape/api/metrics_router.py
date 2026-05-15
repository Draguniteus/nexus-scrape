"""Prometheus metrics FastAPI router."""

from __future__ import annotations

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("/", response_class=Response)
async def metrics_text() -> Response:
    """Return Prometheus metrics in text format."""
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )


@router.get("/json")
async def metrics_json() -> JSONResponse:
    """Return Prometheus metrics in JSON format for debugging."""
    from prometheus_client import (
        CollectorRegistry,
        generate_latest,
        REGISTRY,
    )
    import json

    output: dict[str, list] = {"metrics": []}

    for metric in REGISTRY.collect():
        for sample in metric.samples:
            output["metrics"].append({
                "name": sample.name,
                "labels": dict(sample.labels),
                "value": sample.value,
            })

    return JSONResponse(content=output)