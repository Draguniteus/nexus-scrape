from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from pathlib import Path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ─── Storage mode ────────────────────────────────────────────────────────
    # "neo4j"  = real Neo4j (requires Docker or local Neo4j)
    # "memory" = in-memory only (no external deps, not persistent)
    STORAGE_MODE: str = "memory"

    # ─── Neo4j (used when STORAGE_MODE="neo4j") ──────────────────────────────
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "password"
    NEO4J_DATABASE: str = "neo4j"

    # ─── Redis (used when STORAGE_MODE="neo4j") ─────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"

    # ─── API Keys (free-tier) ────────────────────────────────────────────────
    OPENCORPORATES_API_KEY: str = ""
    COURTLISTENER_API_KEY: str = ""
    OPENSANCTIONS_API_KEY: str = ""
    FEC_API_KEY: str = ""
    ETHERSCAN_API_KEY: str = ""
    COINGECKO_API_KEY: str = ""
    VIRUSTOTAL_API_KEY: str = ""
    ABUSEIPDB_API_KEY: str = ""
    ALIENVAULT_OTX_API_KEY: str = ""
    URLSCAN_API_KEY: str = ""
    GOOGLE_SAFE_BROWSING_API_KEY: str = ""
    HAVEIBEENPWNED_API_KEY: str = ""
    TOMBA_API_KEY: str = ""

    # ─── News APIs (free-tier) ───────────────────────────────────────────────
    NEWS_API_KEY: str = ""
    GNEWS_API_KEY: str = ""
    NEWSCATCHER_API_KEY: str = ""
    NEWSDATA_API_KEY: str = ""

    # ─── MiniMax (user's existing token plan) ─────────────────────────────────
    MINIMAX_API_KEY: str = ""
    MINIMAX_BASE_URL: str = "https://api.minimax.chat/v1"
    MINIMAX_MODEL: str = "MiniMax-Text-01"
    MINIMAX_EMBEDDING_MODEL: str = "embo1"

    # ─── Anthropic Claude (fallback LLM) ─────────────────────────────────────
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_MODEL: str = "claude-sonnet-4-20250514"

    # ─── Rate limits ─────────────────────────────────────────────────────────
    OPENCORPORATES_RATE_LIMIT: float = 1 / 60
    COURTLISTENER_RATE_LIMIT: float = 1000 / 86400
    OPENSANCTIONS_RATE_LIMIT: float = 60 / 60
    FEC_RATE_LIMIT: float = 10 / 60
    ETHERSCAN_RATE_LIMIT: float = 5
    COINGECKO_RATE_LIMIT: float = 30 / 60
    VIRUSTOTAL_RATE_LIMIT: float = 4 / 60
    ABUSEIPDB_RATE_LIMIT: float = 1000 / 86400
    DOMAINSDB_RATE_LIMIT: float = 20 / 60
    USASPENDING_RATE_LIMIT: float = 20 / 60
    EDGAR_RATE_LIMIT: float = 10
    PATENTSVIEW_RATE_LIMIT: float = 10 / 60
    NEWS_API_RATE_LIMIT: float = 100 / 86400  # 100/day
    GNEWS_RATE_LIMIT: float = 60 / 60
    NEWSCATCHER_RATE_LIMIT: float = 2000 / 86400  # 2k credits
    NEWSDATA_RATE_LIMIT: float = 200 / 86400  # ~200/day

    # ─── Pivot engine defaults ───────────────────────────────────────────────
    DEFAULT_MAX_DEPTH: int = 3
    DEFAULT_MAX_NODES: int = 500
    RELATIONSHIP_STRENGTH_THRESHOLD: float = 0.6
    DEDUP_RAPIDFUZZ_THRESHOLD: float = 0.85
    VECTOR_SIMILARITY_THRESHOLD: float = 0.80
    EMBEDDING_DIM: int = 384  # all-MiniLM-L6-v2 = 384 dimensions (sentence-transformers local)

    # ─── Observability ─────────────────────────────────────────────────────────
    PROMETHEUS_PORT: int = 9090
    METRICS_ENABLED: bool = True

    # ─── Worker ───────────────────────────────────────────────────────────────
    RQQUEUE_NAME: str = "nexus_pivots"


@lru_cache
def get_settings() -> Settings:
    return Settings()
