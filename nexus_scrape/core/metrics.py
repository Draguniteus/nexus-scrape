"""Prometheus metrics instrumentation for Nexus Scrape."""

from __future__ import annotations

from prometheus_client import Counter, Histogram, Gauge

# ── Pivot Discovery ───────────────────────────────────────────────────────────

nexus_pivot_nodes_total = Counter(
    "nexus_pivot_nodes_total",
    "Total number of pivot nodes discovered",
    ["entity_type", "source"],
)

nexus_pivot_relationships_total = Counter(
    "nexus_pivot_relationships_total",
    "Total number of pivot relationships discovered",
    ["relationship_type", "source"],
)

# ── API Performance ─────────────────────────────────────────────────────────────

nexus_api_request_duration_seconds = Histogram(
    "nexus_api_request_duration_seconds",
    "HTTP request duration to external APIs",
    ["endpoint", "method"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

nexus_rate_limit_wait_seconds = Histogram(
    "nexus_rate_limit_wait_seconds",
    "Time spent waiting for rate-limit tokens",
    ["client"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
)

# ── LLM Calls ──────────────────────────────────────────────────────────────────

nexus_llm_calls_total = Counter(
    "nexus_llm_calls_total",
    "Total LLM API calls made",
    ["provider", "outcome"],
)

# ── Jobs ───────────────────────────────────────────────────────────────────────

nexus_jobs_total = Counter(
    "nexus_jobs_total",
    "Total pivot jobs by terminal status",
    ["status"],
)

# ── Graph State ────────────────────────────────────────────────────────────────

nexus_active_nodes = Gauge(
    "nexus_active_nodes",
    "Current number of nodes in the graph",
)

nexus_active_relationships = Gauge(
    "nexus_active_relationships",
    "Current number of relationships in the graph",
)