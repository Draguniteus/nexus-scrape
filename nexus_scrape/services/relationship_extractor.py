"""LLM-driven relationship extraction using Claude or MiniMax."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from nexus_scrape.core.config import get_settings
from nexus_scrape.core import metrics as _metrics
from nexus_scrape.models import Entity, Relationship, RiskSignal, WSEventType

logger = logging.getLogger(__name__)

# Sentence-transformers model for local embeddings (384-dim for all-MiniLM-L6-v2)
_ST_MODEL: "SentenceTransformer | None" = None

logger = logging.getLogger(__name__)

# Strict JSON schema for Claude strict_mode
LLM_SCHEMA = {
    "type": "object",
    "properties": {
        "entities": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "type": {"type": "string", "enum": ["PERSON", "COMPANY", "EMAIL", "DOMAIN", "CRYPTO_WALLET", "DOCUMENT_HASH"]},
                    "name": {"type": "string"},
                },
                "required": ["id", "type", "name"],
            },
        },
        "relationships": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "source_id": {"type": "string"},
                    "target_id": {"type": "string"},
                    "relationship_type": {"type": "string"},
                    "strength": {"type": "number", "minimum": 0, "maximum": 1},
                    "evidence": {"type": "string"},
                    "temporal": {
                        "type": "object",
                        "properties": {
                            "start_date": {"type": "string"},
                            "end_date": {"type": "string"},
                        },
                    },
                },
                "required": ["source_id", "target_id", "relationship_type", "strength"],
            },
        },
        "risk_signals": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": ["entities", "relationships", "risk_signals"],
}


class RelationshipExtractor:
    """Calls LLM (Claude or MiniMax) with strict JSON schema for NER + relationship extraction."""

    def __init__(self, settings: dict[str, Any] | None = None):
        self._settings = settings or {}
        self._anthropic_key = self._settings.get("ANTHROPIC_API_KEY", "")
        self._minimax_key = self._settings.get("MINIMAX_API_KEY", "")
        self._minimax_base = self._settings.get("MINIMAX_BASE_URL", "https://api.minimax.chat/v1")
        self._model = self._settings.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
        self._embedding_dim = self._settings.get("EMBEDDING_DIM", 1024)

    async def extract(
        self,
        source_entity: Entity,
        raw_text: str,
        context: str = "",
    ) -> dict[str, Any]:
        """Send raw text to LLM, return parsed entities + relationships."""
        prompt = self._build_prompt(source_entity, raw_text, context)

        if self._minimax_key:
            return await self._call_minimax(prompt)
        elif self._anthropic_key:
            return await self._call_anthropic(prompt)
        else:
            logger.warning("No LLM API key configured — returning empty extraction")
            return {"entities": [], "relationships": [], "risk_signals": []}

    def _build_prompt(
        self,
        source_entity: Entity,
        raw_text: str,
        context: str,
    ) -> str:
        return f"""You are an OSINT intelligence analyst. Extract structured entities and relationships from the following data.

SOURCE ENTITY: {source_entity.name} ({source_entity.type.value})
CONTEXT: {context}
RAW DATA:
{raw_text}

Return a JSON object with this exact schema:
{json.dumps(LLM_SCHEMA, indent=2)}

Rules:
- Only extract entities directly mentioned or clearly implied
- Relationship strength 0.0-1.0 (1.0 = definitively confirmed)
- relationship_type must be one of: OWNS, EMPLOYS, CONTRACTS, SUBSIDIARY, BOARD_MEMBER, SHAREHOLDER, PARTNER, FAMILY, SANCTIONED, PEP, ADVERSE_MEDIA, IDENTIFIES, HOSTS, REGISTERED, FILED, DONATED, GRANTED, OTHER
- risk_signals must be from: OFAC_SANCTIONS, EU_SANCTIONS, UN_SANCTIONS, UK_SANCTIONS, PEP, ADVERSE_MEDIA, CRIMINAL, LEGAL_DISPUTE, HIGH_RISK_INDUSTRY, GOVT_ROLE, CONFLICT_OF_INTEREST, UNVERIFIABLE
- If no entities or relationships found, return empty arrays
"""

    async def _call_anthropic(self, prompt: str) -> dict[str, Any]:
        """Call Anthropic Claude with strict JSON schema."""
        provider = "anthropic"
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": self._anthropic_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json={
                        "model": self._model,
                        "max_tokens": 2048,
                        "system": "You are a precise OSINT analyst. Return ONLY valid JSON matching the schema provided.",
                        "messages": [{"role": "user", "content": prompt}],
                        "thinking": {
                            "type": "disabled",
                        },
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["content"][0]["text"]
                result = json.loads(text)
                _metrics.nexus_llm_calls_total.labels(provider=provider, outcome="success").inc()
                return result
        except Exception as e:
            _metrics.nexus_llm_calls_total.labels(provider=provider, outcome="error").inc()
            raise

    async def _call_minimax(self, prompt: str) -> dict[str, Any]:
        """Call MiniMax chat completions API."""
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    f"{self._minimax_base}/text/chatcompletion_v2",
                    headers={
                        "Authorization": f"Bearer {self._minimax_key}",
                        "content-type": "application/json",
                    },
                    json={
                        "model": self._settings.get("MINIMAX_MODEL", "MiniMax-Text-01"),
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": 2048,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
                text = data["choices"][0]["message"]["content"]
                # MiniMax may return JSON wrapped in markdown code blocks
                if text.startswith("```"):
                    lines = text.split("\n")
                    text = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
                result = json.loads(text)
                if not result.get("entities") and not result.get("relationships"):
                    _metrics.nexus_llm_calls_total.labels(provider="minimax", outcome="empty").inc()
                else:
                    _metrics.nexus_llm_calls_total.labels(provider="minimax", outcome="success").inc()
                return result
        except Exception as e:
            _metrics.nexus_llm_calls_total.labels(provider="minimax", outcome="error").inc()
            raise

    def _get_st_model(self) -> "SentenceTransformer":
        """Lazily load sentence-transformers model on first use."""
        global _ST_MODEL
        if _ST_MODEL is None:
            from sentence_transformers import SentenceTransformer
            _ST_MODEL = SentenceTransformer("all-MiniLM-L6-v2")
            logger.info("Loaded sentence-transformers: all-MiniLM-L6-v2 (384-dim)")
        return _ST_MODEL

    async def embed_text(self, text: str) -> list[float]:
        """Get embedding vector for text dedup similarity.

        Strategy:
        1. Sentence-transformers (local, no API key needed) — all-MiniLM-L6-v2
        2. MiniMax API (if key works)
        3. Zero vector fallback (pipeline continues, dedup less accurate)
        """
        # Try local sentence-transformers first (no external dependencies)
        try:
            model = self._get_st_model()
            # encode is sync, run in thread pool to not block event loop
            import asyncio
            loop = asyncio.get_running_loop()
            embedding = await loop.run_in_executor(None, model.encode, text[:8192])
            return embedding.tolist()
        except Exception as e:
            logger.debug(f"sentence-transformers embedding failed: {e}")

        # Fallback to MiniMax API
        if self._minimax_key:
            try:
                return await self._minimax_embedding(text)
            except Exception:
                pass

        # Final fallback: zero vector
        return [0.0] * self._embedding_dim

    async def _minimax_embedding(self, text: str) -> list[float]:
        """Call MiniMax embedding endpoint."""
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{self._minimax_base}/embeddings",
                headers={"Authorization": f"Bearer {self._minimax_key}"},
                json={
                    "model": getattr(self._settings, "MINIMAX_EMBEDDING_MODEL", "embo1"),
                    "input": text[:8192],
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["data"][0]["embedding"]
