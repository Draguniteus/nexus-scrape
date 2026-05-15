from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, computed_field


# ─────────────────────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────────────────────


class EntityType(str, Enum):
    COMPANY = "COMPANY"
    PERSON = "PERSON"
    EMAIL = "EMAIL"
    DOMAIN = "DOMAIN"
    CRYPTO_WALLET = "CRYPTO_WALLET"
    DOCUMENT_HASH = "DOCUMENT_HASH"
    IP_ADDRESS = "IP_ADDRESS"
    PHONE_NUMBER = "PHONE_NUMBER"
    OTHER = "OTHER"


class RelationshipType(str, Enum):
    OWNS = "OWNS"
    EMPLOYS = "EMPLOYS"
    CONTRACTS = "CONTRACTS"
    SUBSIDIARY = "SUBSIDIARY"
    BOARD_MEMBER = "BOARD_MEMBER"
    SHAREHOLDER = "SHAREHOLDER"
    PARTNER = "PARTNER"
    FAMILY = "FAMILY"
    SANCTIONED = "SANCTIONED"
    PEP = "PEP"
    ADVERSE_MEDIA = "ADVERSE_MEDIA"
    IDENTIFIES = "IDENTIFIES"
    HOSTS = "HOSTS"
    REGISTERED = "REGISTERED"
    FILED = "FILED"
    DONATED = "DONATED"
    GRANTED = "GRANTED"
    OTHER = "OTHER"


class RiskSignal(str, Enum):
    OFAC_SANCTIONS = "OFAC_SANCTIONS"
    EU_SANCTIONS = "EU_SANCTIONS"
    UN_SANCTIONS = "UN_SANCTIONS"
    UK_SANCTIONS = "UK_SANCTIONS"
    PEP = "PEP"
    ADVERSE_MEDIA = "ADVERSE_MEDIA"
    CRIMINAL = "CRIMINAL"
    LEGAL_DISPUTE = "LEGAL_DISPUTE"
    HIGH_RISK_INDUSTRY = "HIGH_RISK_INDUSTRY"
    GOVT_ROLE = "GOVT_ROLE"
    CONFLICT_OF_INTEREST = "CONFLICT_OF_INTEREST"
    UNVERIFIABLE = "UNVERIFIABLE"


class JobStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


# ─────────────────────────────────────────────────────────────────────────────
# Seed Entity (discriminated union — entry point for pivoting)
# ─────────────────────────────────────────────────────────────────────────────


class SeedCompany(BaseModel):
    type: Literal["COMPANY"] = "COMPANY"
    name: str
    jurisdiction: str | None = None
    registration_number: str | None = None


class SeedPerson(BaseModel):
    type: Literal["PERSON"] = "PERSON"
    name: str
    email: str | None = None
    country: str | None = None


class SeedEmail(BaseModel):
    type: Literal["EMAIL"] = "EMAIL"
    email: str


class SeedDomain(BaseModel):
    type: Literal["DOMAIN"] = "DOMAIN"
    domain: str


class SeedCryptoWallet(BaseModel):
    type: Literal["CRYPTO_WALLET"] = "CRYPTO_WALLET"
    address: str
    blockchain: str = "ethereum"


class SeedDocumentHash(BaseModel):
    type: Literal["DOCUMENT_HASH"] = "DOCUMENT_HASH"
    hash: str
    hash_type: str = "SHA256"


SeedEntity = Annotated[
    SeedCompany | SeedPerson | SeedEmail | SeedDomain | SeedCryptoWallet | SeedDocumentHash,
    Field(discriminator="type"),
]


# ─────────────────────────────────────────────────────────────────────────────
# Core Entity
# ─────────────────────────────────────────────────────────────────────────────


class Entity(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: UUID = Field(default_factory=uuid4)
    type: EntityType
    name: str
    aliases: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    # Provenance
    source: str = ""
    source_id: str | None = None

    # Risk fields
    risk_score: "RiskScore | float" = 0.0
    confidence: float = 0.0
    sanctions_flag: bool = False
    pep_flag: bool = False
    risk_signals: list[RiskSignal] = Field(default_factory=list)

    # Type-specific properties
    properties: dict[str, Any] = Field(default_factory=dict)

    # Embedding vector
    embedding: list[float] | None = None

    # Temporal
    inception_date: str | None = None
    dissolution_date: str | None = None

    @computed_field
    @property
    def type_hash(self) -> str:
        return f"{self.type.value}:{self.name.lower().strip()}"


# ─────────────────────────────────────────────────────────────────────────────
# Relationship
# ─────────────────────────────────────────────────────────────────────────────


class Temporal(BaseModel):
    start_date: str | None = None
    end_date: str | None = None
    confidence: str | None = None


class Relationship(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: UUID = Field(default_factory=uuid4)
    source_id: UUID
    target_id: UUID
    relationship_type: RelationshipType
    strength: float = Field(ge=0.0, le=1.0)
    evidence: str = ""
    temporal: Temporal | None = None
    source: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ─────────────────────────────────────────────────────────────────────────────
# Risk Scoring
# ─────────────────────────────────────────────────────────────────────────────


class RiskFactor(BaseModel):
    signal: RiskSignal
    weight: float
    description: str
    source: str | None = None
    raw_value: Any = None


class RiskScore(BaseModel):
    entity_id: UUID
    overall_score: float = Field(ge=0.0, le=100.0)
    confidence: float = Field(ge=0.0, le=1.0)
    factors: list[RiskFactor] = Field(default_factory=list)
    conflict_of_interest: bool = False
    conflict_details: str | None = None
    news_articles: list[dict[str, Any]] = Field(default_factory=list)  # recent news hits
    calculated_at: datetime = Field(default_factory=datetime.utcnow)


# ─────────────────────────────────────────────────────────────────────────────
# Pivot Job
# ─────────────────────────────────────────────────────────────────────────────


class PivotJob(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    seed: SeedEntity
    status: JobStatus = JobStatus.PENDING
    max_depth: int = 3
    max_nodes: int = 500
    nodes_discovered: int = 0
    relationships_discovered: int = 0
    errors: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: datetime | None = None
    completed_at: datetime | None = None


# ─────────────────────────────────────────────────────────────────────────────
# Graph Update
# ─────────────────────────────────────────────────────────────────────────────


class GraphUpdate(BaseModel):
    job_id: UUID
    new_entities: list[Entity] = Field(default_factory=list)
    updated_entities: list[Entity] = Field(default_factory=list)
    new_relationships: list[Relationship] = Field(default_factory=list)
    total_nodes: int = 0
    total_relationships: int = 0
    depth_reached: int = 0
    pivot_errors: list[str] = Field(default_factory=list)

    @property
    def errors(self) -> list[str]:
        return self.pivot_errors


# ─────────────────────────────────────────────────────────────────────────────
# API Response Models
# ─────────────────────────────────────────────────────────────────────────────


class EntityStub(BaseModel):
    type: EntityType
    name: str
    source_id: str | None = None
    properties: dict[str, Any] = Field(default_factory=dict)
    source: str = ""


class APIRelationship(BaseModel):
    source_name: str
    target_name: str
    relationship_type: RelationshipType
    strength: float = 0.5
    evidence: str = ""
    temporal: Temporal | None = None
    source: str = ""


# ─────────────────────────────────────────────────────────────────────────────
# WebSocket Events
# ─────────────────────────────────────────────────────────────────────────────


class WSEventType(str, Enum):
    PIVOT_STARTED = "PIVOT_STARTED"
    NODE_DISCOVERED = "NODE_DISCOVERED"
    RELATIONSHIP_DISCOVERED = "RELATIONSHIP_DISCOVERED"
    RISK_UPDATED = "RISK_UPDATED"
    PROGRESS = "PROGRESS"
    PIVOT_COMPLETED = "PIVOT_COMPLETED"
    PIVOT_FAILED = "PIVOT_FAILED"


class WSGraphEvent(BaseModel):
    event: WSEventType
    job_id: UUID
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
