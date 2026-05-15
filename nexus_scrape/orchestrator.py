"""PivotOrchestrator — BFS recursive pivot engine with deduplication and LLM extraction."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from nexus_scrape.clients.abuseipdb import AbuseIPDBClient
from nexus_scrape.clients.coingecko import CoinGeckoClient
from nexus_scrape.clients.courtlistener import CourtListenerClient
from nexus_scrape.clients.domainsdb import DomainsDBClient
from nexus_scrape.clients.edgar import EdgarClient
from nexus_scrape.clients.etherscan import EtherscanClient
from nexus_scrape.clients.fec import FECClient
from nexus_scrape.clients.opencorporates import OpenCorporatesClient
from nexus_scrape.clients.opensanctions import OpenSanctionsClient
from nexus_scrape.services.news_service import NewsService
from nexus_scrape.clients.patentsview import PatentsViewClient
from nexus_scrape.clients.usaspending import USAspendingClient
from nexus_scrape.clients.virustotal import VirusTotalClient
from nexus_scrape.core.config import Settings, get_settings
from nexus_scrape.core import metrics as _metrics
from nexus_scrape.db.cypher_queries import find_similar_entities, upsert_entity, upsert_relationship
from nexus_scrape.db import get_graph
from nexus_scrape.models import (
    Entity,
    EntityStub,
    EntityType,
    GraphUpdate,
    Relationship,
    RelationshipType,
    RiskScore,
    RiskSignal,
    SeedEntity,
    SeedCompany,
    SeedCryptoWallet,
    SeedDomain,
    SeedDocumentHash,
    SeedEmail,
    SeedPerson,
    WSGraphEvent,
    WSEventType,
)
from nexus_scrape.services.relationship_extractor import RelationshipExtractor
from nexus_scrape.services.risk_engine import RiskEngine
from nexus_scrape.services.checkpointer import (
    CheckpointState,
    save_checkpoint,
    load_checkpoint,
    delete_checkpoint,
)

logger = logging.getLogger(__name__)


@dataclass
class _PivotTask:
    entity: Entity
    depth: int
    parent_id: UUID | None = None
    relationship_strength: float = 1.0


@dataclass
class _DiscoveredEntity:
    stub: EntityStub
    discovered_by: Entity
    strength: float
    relationship_type: RelationshipType
    source: str


class PivotOrchestrator:
    """Recursive BFS pivot engine — the core intelligence-gathering algorithm."""

    CHECKPOINT_EVERY = 20  # save checkpoint every N processed nodes

    def __init__(
        self,
        settings: Settings | None = None,
        ws_emitter: callable | None = None,
        job_id: UUID | None = None,
    ):
        self._settings = settings or get_settings()
        self._ws_emitter = ws_emitter  # async fn(WSGraphEvent) → None
        self._job_id = job_id or uuid4()
        self._extractor = RelationshipExtractor({
            "ANTHROPIC_API_KEY": self._settings.ANTHROPIC_API_KEY,
            "MINIMAX_API_KEY": self._settings.MINIMAX_API_KEY,
            "MINIMAX_BASE_URL": self._settings.MINIMAX_BASE_URL,
            "ANTHROPIC_MODEL": self._settings.ANTHROPIC_MODEL,
            "MINIMAX_MODEL": self._settings.MINIMAX_MODEL,
            "MINIMAX_EMBEDDING_MODEL": self._settings.MINIMAX_EMBEDDING_MODEL,
            "EMBEDDING_DIM": self._settings.EMBEDDING_DIM,
        })
        self._risk_engine = RiskEngine(
            opensanctions_client=OpenSanctionsClient(
                api_key=self._settings.OPENSANCTIONS_API_KEY,
            ),
            castellum_client=None,
            dilisense_client=None,
            news_service=NewsService(),
        )
        self._pool = get_graph()
        self._stopping = False
        self._nodes_since_checkpoint = 0

    # ─── Public API ────────────────────────────────────────────────────────────

    async def pivot(
        self,
        seed: SeedEntity,
        max_depth: int = 3,
        max_nodes: int = 500,
        job_id: UUID | None = None,
    ) -> GraphUpdate:
        """Run BFS pivot from seed entity. Emits graph updates via WebSocket.

        If job_id is provided, checkpointing is enabled — the job can be resumed.
        """
        effective_job_id = job_id or self._job_id
        update = GraphUpdate(job_id=effective_job_id)

        # ── Attempt to resume from checkpoint ───────────────────────────────
        checkpoint = load_checkpoint(effective_job_id)
        if checkpoint:
            logger.info(f"Resuming job {effective_job_id} from checkpoint — "
                       f"{checkpoint.nodes_discovered} nodes, depth {checkpoint.depth_reached}")
            seen_names: set[str] = set(checkpoint.seen_names)
            processed_ids: set[UUID] = set(UUID(uid) for uid in checkpoint.processed_ids)
            update.total_nodes = checkpoint.nodes_discovered
            update.depth_reached = checkpoint.depth_reached
            # Re-enqueue all checkpointed entities as pivot tasks for reprocessing
            queue: asyncio.Queue[_PivotTask] = asyncio.Queue()
            for ent_data in checkpoint.entities:
                try:
                    ent = Entity(**ent_data)
                    depth = ent_data.get("_depth", 0)
                    await queue.put(_PivotTask(entity=ent, depth=depth))
                except Exception:
                    pass
            # Reseed seen_names with the seed name
            if checkpoint.seed:
                seed_name = checkpoint.seed.get("name", "")
                if seed_name:
                    seen_names.add(seed_name.lower())
        else:
            # Fresh start
            seen_names = set()
            processed_ids = set()
            queue = asyncio.Queue()

            # Convert seed to initial Entity
            seed_entity = await self._seed_to_entity(seed)
            seed_entity.source = "seed"
            await upsert_entity(seed_entity)
            update.new_entities.append(seed_entity)
            await self._emit(WSEventType.NODE_DISCOVERED, effective_job_id, {"entity": seed_entity.model_dump()})

            # Score seed entity immediately (mandatory sanctions/PEP screening)
            if seed_entity.type.value in ("PERSON", "COMPANY"):
                risk = await self._risk_engine.score_entity(seed_entity)
                seed_entity.risk_score = risk
                seed_entity.risk_signals = [f.signal for f in risk.factors]
                seed_entity.confidence = risk.confidence
                seed_entity.sanctions_flag = any(s.value.startswith("SANCTIONS") for s in seed_entity.risk_signals)
                seed_entity.pep_flag = any(s == RiskSignal.PEP for s in seed_entity.risk_signals)
                await upsert_entity(seed_entity)
                await self._emit(WSEventType.RISK_UPDATED, effective_job_id, {
                    "entity_id": str(seed_entity.id),
                    "risk_score": risk.overall_score,
                    "signals": [s.value for s in seed_entity.risk_signals],
                })

            await queue.put(_PivotTask(entity=seed_entity, depth=0))

        while not queue.empty() and update.total_nodes < max_nodes:
            if self._stopping:
                break

            task: _PivotTask = await queue.get()
            entity = task.entity

            if entity.id in processed_ids:
                continue
            processed_ids.add(entity.id)
            self._nodes_since_checkpoint += 1

            # ── Check deduplication ─────────────────────────────────────
            if await self._is_duplicate(entity):
                logger.debug(f"Deduplicating {entity.name}")
                continue

            # ── Discover new entities from this node ───────────────────────
            discovered = await self._discover_from_entity(entity, task.depth)

            for d in discovered:
                if d.stub.name.lower() in seen_names:
                    continue
                seen_names.add(d.stub.name.lower())

                new_entity = await self._stub_to_entity(d.stub, entity)
                await upsert_entity(new_entity)
                update.new_entities.append(new_entity)
                update.total_nodes += 1

                _metrics.nexus_pivot_nodes_total.labels(
                    entity_type=new_entity.type.value,
                    source=d.source,
                ).inc()

                await self._emit(WSEventType.NODE_DISCOVERED, effective_job_id, {"entity": new_entity.model_dump()})

                # Create relationship
                rel = Relationship(
                    source_id=entity.id,
                    target_id=new_entity.id,
                    relationship_type=d.relationship_type,
                    strength=d.strength,
                    source=d.source,
                )
                await upsert_relationship(rel)
                update.new_relationships.append(rel)
                update.total_relationships += 1

                _metrics.nexus_pivot_relationships_total.labels(
                    relationship_type=d.relationship_type.value,
                    source=d.source,
                ).inc()

                await self._emit(WSEventType.RELATIONSHIP_DISCOVERED, effective_job_id, {"relationship": rel.model_dump()})

                # ── Enqueue if within depth and strength threshold ─────────
                if task.depth < max_depth and d.strength >= self._settings.RELATIONSHIP_STRENGTH_THRESHOLD:
                    await queue.put(_PivotTask(entity=new_entity, depth=task.depth + 1, parent_id=entity.id))

                # ── Risk score update ─────────────────────────────────────
                if new_entity.type.value in ("PERSON", "COMPANY"):
                    risk = await self._risk_engine.score_entity(new_entity)
                    new_entity.risk_score = risk
                    new_entity.risk_signals = [f.signal for f in risk.factors]
                    new_entity.confidence = risk.confidence
                    new_entity.sanctions_flag = any(s.value.startswith("SANCTIONS") for s in new_entity.risk_signals)
                    new_entity.pep_flag = any(s == RiskSignal.PEP for s in new_entity.risk_signals)
                    await upsert_entity(new_entity)
                    await self._emit(WSEventType.RISK_UPDATED, effective_job_id, {
                        "entity_id": str(new_entity.id),
                        "risk_score": risk.overall_score,
                        "signals": [s.value for s in new_entity.risk_signals],
                    })

            update.depth_reached = max(update.depth_reached, task.depth)

            # ── Checkpoint ─────────────────────────────────────────────────
            if self._nodes_since_checkpoint >= self.CHECKPOINT_EVERY:
                self._save_checkpoint(effective_job_id, seed, queue, seen_names,
                                      processed_ids, update, max_depth, max_nodes)
                self._nodes_since_checkpoint = 0

        # Clean up checkpoint on successful completion
        delete_checkpoint(effective_job_id)

        await self._emit(WSEventType.PIVOT_COMPLETED, effective_job_id, {
            "total_nodes": update.total_nodes,
            "total_relationships": update.total_relationships,
            "depth_reached": update.depth_reached,
        })

        return update

    def _save_checkpoint(
        self,
        job_id: UUID,
        seed: SeedEntity,
        queue: asyncio.Queue,
        seen_names: set[str],
        processed_ids: set[UUID],
        update: GraphUpdate,
        max_depth: int,
        max_nodes: int,
    ) -> None:
        """Serialize current BFS state to Redis."""
        try:
            # Snapshot queue items (without entity objects — serialize to dicts)
            queue_items = []
            items = list(queue._queue)  # access private _queue for snapshot
            for t in items:
                ent_dict = t.entity.model_dump()
                ent_dict["_depth"] = t.depth
                queue_items.append(ent_dict)

            state = CheckpointState(
                entities=queue_items,
                relationships=[r.model_dump() for r in update.new_relationships],
                processed_ids=[str(uid) for uid in processed_ids],
                seen_names=list(seen_names),
                depth_reached=update.depth_reached,
                nodes_discovered=update.total_nodes,
                job_id=str(job_id),
                seed=seed.model_dump() if hasattr(seed, "model_dump") else {"name": str(seed)},
                max_depth=max_depth,
                max_nodes=max_nodes,
            )
            save_checkpoint(job_id, state)
            logger.debug(f"Checkpoint saved for job {job_id} at {update.total_nodes} nodes")
        except Exception as e:
            logger.warning(f"Checkpoint save failed: {e}")

    # ─── Entity Conversion ───────────────────────────────────────────────────

    async def _seed_to_entity(self, seed: SeedEntity) -> Entity:
        """Convert a SeedEntity to a full Entity."""
        type_map = {
            "COMPANY": EntityType.COMPANY,
            "PERSON": EntityType.PERSON,
            "EMAIL": EntityType.EMAIL,
            "DOMAIN": EntityType.DOMAIN,
            "CRYPTO_WALLET": EntityType.CRYPTO_WALLET,
            "DOCUMENT_HASH": EntityType.DOCUMENT_HASH,
        }
        seed_type = seed.type.value if hasattr(seed.type, "value") else seed.type
        entity_type = type_map.get(seed_type, EntityType.OTHER)

        name = ""
        if isinstance(seed, SeedCompany):
            name = seed.name
        elif isinstance(seed, SeedPerson):
            name = seed.name
        elif isinstance(seed, SeedEmail):
            name = seed.email
        elif isinstance(seed, SeedDomain):
            name = seed.domain
        elif isinstance(seed, SeedCryptoWallet):
            name = seed.address
        elif isinstance(seed, SeedDocumentHash):
            name = seed.hash

        return Entity(
            type=entity_type,
            name=name,
            source="seed",
            properties={},
        )

    async def _stub_to_entity(self, stub: EntityStub, parent: Entity) -> Entity:
        """Convert an EntityStub to a full Entity with embedding."""
        embedding = await self._extractor.embed_text(stub.name)
        return Entity(
            type=stub.type,
            name=stub.name,
            aliases=[],
            source=stub.source,
            source_id=stub.source_id,
            properties=stub.properties,
            embedding=embedding,
        )

    async def _is_duplicate(self, entity: Entity) -> bool:
        """Check if entity is a near-duplicate using rapidfuzz + vector similarity."""
        try:
            # Check vector similarity first if embedding available
            if entity.embedding:
                similar = await find_similar_entities(
                    entity.embedding,
                    threshold=self._settings.VECTOR_SIMILARITY_THRESHOLD,
                )
                if similar:
                    return True

            # Fallback: check type_hash uniqueness in Neo4j
            existing = await self._pool.single(
                "MATCH (e:Entity {type_hash: $th}) RETURN e.id",
                {"th": entity.type_hash},
            )
            return existing is not None
        except Exception as e:
            logger.warning(f"Dedup check failed: {e}")
            return False

    # ─── API Discovery (per entity type) ─────────────────────────────────────

    async def _discover_from_entity(
        self,
        entity: Entity,
        depth: int,
    ) -> list[_DiscoveredEntity]:
        """Query all applicable API clients for an entity, return discovered stubs."""
        if entity.type == EntityType.COMPANY:
            return await self._discover_company(entity)
        elif entity.type == EntityType.PERSON:
            return await self._discover_person(entity)
        elif entity.type == EntityType.DOMAIN:
            return await self._discover_domain(entity)
        elif entity.type == EntityType.CRYPTO_WALLET:
            return await self._discover_crypto_wallet(entity)
        elif entity.type == EntityType.EMAIL:
            return await self._discover_email(entity)
        return []

    async def _discover_company(self, entity: Entity) -> list[_DiscoveredEntity]:
        """Discover pivots for a COMPANY entity."""
        results: list[_DiscoveredEntity] = []

        # Parallel API calls
        tasks = []

        if self._settings.OPENCORPORATES_API_KEY:
            tasks.append(self._discover_opencorporates(entity))
        if self._settings.EDGAR_RATE_LIMIT:
            tasks.append(self._discover_edgar(entity))
        if self._settings.USASPENDING_RATE_LIMIT:
            tasks.append(self._discover_usaspending(entity))
        if self._settings.PATENTSVIEW_RATE_LIMIT:
            tasks.append(self._discover_patentsview(entity))
        # NOTE: PatentsView API (api.patentsview.org) now returns HTML instead of JSON
        # (service may be migrated/deprecated) — skip to avoid spurious errors
        # tasks.append(self._discover_patentsview(entity))
        if self._settings.FEC_RATE_LIMIT:
            tasks.append(self._discover_fec_company(entity))

        for coro in asyncio.as_completed(tasks):
            try:
                results.extend(await coro)
            except Exception as e:
                logger.warning(f"Company discovery error: {e}")

        return results

    async def _discover_person(self, entity: Entity) -> list[_DiscoveredEntity]:
        """Discover pivots for a PERSON entity."""
        results: list[_DiscoveredEntity] = []
        tasks = []

        if self._settings.OPENCORPORATES_API_KEY:
            tasks.append(self._discover_opencorporates_person(entity))
        if self._settings.COURTLISTENER_API_KEY:
            tasks.append(self._discover_courtlistener(entity))
        if self._settings.FEC_RATE_LIMIT:
            tasks.append(self._discover_fec_person(entity))

        for coro in asyncio.as_completed(tasks):
            try:
                results.extend(await coro)
            except Exception as e:
                logger.warning(f"Person discovery error: {e}")

        return results

    async def _discover_domain(self, entity: Entity) -> list[_DiscoveredEntity]:
        """Discover pivots for a DOMAIN entity."""
        results: list[_DiscoveredEntity] = []
        tasks = []

        tasks.append(self._discover_virustotal_domain(entity))
        tasks.append(self._discover_domainsdb(entity))
        tasks.append(self._discover_abuseipdb(entity))

        for coro in asyncio.as_completed(tasks):
            try:
                results.extend(await coro)
            except Exception as e:
                logger.warning(f"Domain discovery error: {e}")

        return results

    async def _discover_crypto_wallet(self, entity: Entity) -> list[_DiscoveredEntity]:
        """Discover pivots for a CRYPTO_WALLET entity."""
        results: list[_DiscoveredEntity] = []
        tasks = []

        if self._settings.ETHERSCAN_API_KEY:
            tasks.append(self._discover_etherscan(entity))
        if self._settings.COINGECKO_API_KEY:
            tasks.append(self._discover_coingecko(entity))

        for coro in asyncio.as_completed(tasks):
            try:
                results.extend(await coro)
            except Exception as e:
                logger.warning(f"Crypto wallet discovery error: {e}")

        return results

    async def _discover_email(self, entity: Entity) -> list[_DiscoveredEntity]:
        """Discover pivots for an EMAIL entity."""
        results: list[_DiscoveredEntity] = []
        # Email → person via Tomba.io (deferred — needs API key)
        return results

    # ─── Per-source discovery coroutines ─────────────────────────────────────

    async def _discover_opencorporates(self, entity: Entity) -> list[_DiscoveredEntity]:
        client = OpenCorporatesClient(api_key=self._settings.OPENCORPORATES_API_KEY)
        try:
            stubs = await client.search_companies(entity.name, limit=10)
            results = []
            for s in stubs:
                results.append(_DiscoveredEntity(
                    stub=s,
                    discovered_by=entity,
                    strength=0.7,
                    relationship_type=RelationshipType.SUBSIDIARY,
                    source="opencorporates",
                ))
            return results
        finally:
            await client.close()

    async def _discover_opencorporates_person(self, entity: Entity) -> list[_DiscoveredEntity]:
        """Find companies where this person is an officer."""
        client = OpenCorporatesClient(api_key=self._settings.OPENCORPORATES_API_KEY)
        try:
            # Search for company by officer name
            stubs = await client.search_companies(entity.name, limit=10)
            results = []
            for s in stubs:
                results.append(_DiscoveredEntity(
                    stub=s,
                    discovered_by=entity,
                    strength=0.6,
                    relationship_type=RelationshipType.BOARD_MEMBER,
                    source="opencorporates",
                ))
            return results
        finally:
            await client.close()

    async def _discover_edgar(self, entity: Entity) -> list[_DiscoveredEntity]:
        client = EdgarClient()
        try:
            result = await client.search_company(name=entity.name)
            if not result:
                return []
            cik = result.source_id
            if not cik:
                return []

            filings = await client.get_filings(cik, limit=10)
            ownership = await client.get_beneficial_ownership(cik, limit=20)

            results = []
            # Add company aliases
            for ticker in result.properties.get("tickers", []):
                results.append(_DiscoveredEntity(
                    stub=EntityStub(
                        type=EntityType.COMPANY,
                        name=ticker,
                        source_id=ticker,
                        source="edgar",
                    ),
                    discovered_by=entity,
                    strength=0.9,
                    relationship_type=RelationshipType.REGISTERED,
                    source="edgar",
                ))

            # Board members from ownership
            for filing in ownership[:10]:
                name = filing.get("rpt_owner_name", "")
                if name:
                    results.append(_DiscoveredEntity(
                        stub=EntityStub(
                            type=EntityType.PERSON,
                            name=name,
                            properties={"form_type": "Form 4"},
                            source="edgar",
                        ),
                        discovered_by=entity,
                        strength=0.8,
                        relationship_type=RelationshipType.BOARD_MEMBER,
                        source="edgar",
                    ))

            return results
        finally:
            await client.close()

    async def _discover_usaspending(self, entity: Entity) -> list[_DiscoveredEntity]:
        client = USAspendingClient()
        try:
            stubs = await client.search_recipients(entity.name, limit=15)
            return [
                _DiscoveredEntity(
                    stub=s,
                    discovered_by=entity,
                    strength=0.7,
                    relationship_type=RelationshipType.CONTRACTS,
                    source="usaspending",
                )
                for s in stubs
            ]
        finally:
            await client.close()

    async def _discover_patentsview(self, entity: Entity) -> list[_DiscoveredEntity]:
        client = PatentsViewClient()
        try:
            stubs = await client.search_assignees(entity.name, limit=15)
            return [
                _DiscoveredEntity(
                    stub=s,
                    discovered_by=entity,
                    strength=0.6,
                    relationship_type=RelationshipType.OTHER,
                    source="patentsview",
                )
                for s in stubs
            ]
        finally:
            await client.close()

    async def _discover_fec_company(self, entity: Entity) -> list[_DiscoveredEntity]:
        """Find PAC/political donations connected to company."""
        client = FECClient(api_key=self._settings.FEC_API_KEY)
        try:
            stubs = await client.search_candidates(query=entity.name, limit=10)
            return [
                _DiscoveredEntity(
                    stub=s,
                    discovered_by=entity,
                    strength=0.5,
                    relationship_type=RelationshipType.DONATED,
                    source="fec",
                )
                for s in stubs
            ]
        finally:
            await client.close()

    async def _discover_fec_person(self, entity: Entity) -> list[_DiscoveredEntity]:
        """Find campaign contributions by this person."""
        client = FECClient(api_key=self._settings.FEC_API_KEY)
        try:
            stubs = await client.search_candidates(query=entity.name, limit=10)
            results = []
            for s in stubs:
                results.append(_DiscoveredEntity(
                    stub=s,
                    discovered_by=entity,
                    strength=0.6,
                    relationship_type=RelationshipType.DONATED,
                    source="fec",
                ))
                # Also get their committees
                committees = await client.get_candidate_committees(s.source_id or "")
                for c in committees[:5]:
                    results.append(_DiscoveredEntity(
                        stub=EntityStub(
                            type=EntityType.COMPANY,
                            name=c.get("name", ""),
                            source_id=c.get("committee_id", ""),
                            properties={"committee_type": c.get("committee_type", "")},
                            source="fec",
                        ),
                        discovered_by=entity,
                        strength=0.5,
                        relationship_type=RelationshipType.DONATED,
                        source="fec",
                    ))
            return results
        finally:
            await client.close()

    async def _discover_courtlistener(self, entity: Entity) -> list[_DiscoveredEntity]:
        client = CourtListenerClient(api_key=self._settings.COURTLISTENER_API_KEY)
        try:
            stubs = await client.search_parties(entity.name, limit=15)
            return [
                _DiscoveredEntity(
                    stub=s,
                    discovered_by=entity,
                    strength=0.5,
                    relationship_type=RelationshipType.LEGAL_DISPUTE if s.type == EntityType.PERSON else RelationshipType.OTHER,
                    source="courtlistener",
                )
                for s in stubs
            ]
        except Exception as e:
            # CourtListener API may fail with DNS resolution error on some networks
            logger.debug(f"CourtListener discovery failed for {entity.name}: {e}")
            return []
        finally:
            await client.close()

    async def _discover_virustotal_domain(self, entity: Entity) -> list[_DiscoveredEntity]:
        client = VirusTotalClient(api_key=self._settings.VIRUSTOTAL_API_KEY)
        try:
            report = await client.get_domain_report(entity.name)
            resolutions = report.get("data", {}).get("attributes", {}).get("last_solved_dns_records", [])
            results = []
            for r in resolutions[:10]:
                ip = r.get("ipv4", "")
                if ip:
                    results.append(_DiscoveredEntity(
                        stub=EntityStub(
                            type=EntityType.IP_ADDRESS,
                            name=ip,
                            source_id=ip,
                            properties={"domain": entity.name},
                            source="virustotal",
                        ),
                        discovered_by=entity,
                        strength=0.6,
                        relationship_type=RelationshipType.HOSTS,
                        source="virustotal",
                    ))
            return results
        finally:
            await client.close()

    async def _discover_domainsdb(self, entity: Entity) -> list[_DiscoveredEntity]:
        client = DomainsDBClient()
        try:
            stubs = await client.search_domains(entity.name, limit=10)
            return [
                _DiscoveredEntity(
                    stub=s,
                    discovered_by=entity,
                    strength=0.5,
                    relationship_type=RelationshipType.HOSTS,
                    source="domainsdb",
                )
                for s in stubs
            ]
        finally:
            await client.close()

    async def _discover_abuseipdb(self, entity: Entity) -> list[_DiscoveredEntity]:
        if entity.type != EntityType.IP_ADDRESS:
            return []
        client = AbuseIPDBClient(api_key=self._settings.ABUSEIPDB_API_KEY)
        try:
            report = await client.check_ip(entity.name)
            return [_DiscoveredEntity(
                stub=EntityStub(
                    type=EntityType.IP_ADDRESS,
                    name=entity.name,
                    properties={
                        "abuse_score": report.get("abuseConfidenceScore", 0),
                        "country": report.get("countryCode", ""),
                        "usage_type": report.get("usageType", ""),
                    },
                    source="abuseipdb",
                ),
                discovered_by=entity,
                strength=0.8,
                relationship_type=RelationshipType.OTHER,
                source="abuseipdb",
            )]
        finally:
            await client.close()

    async def _discover_etherscan(self, entity: Entity) -> list[_DiscoveredEntity]:
        client = EtherscanClient(api_key=self._settings.ETHERSCAN_API_KEY)
        try:
            txs = await client.get_wallet_transactions(entity.name, limit=20)
            other_addresses: set[str] = set()
            for tx in txs:
                to_addr = tx.get("to", "")
                from_addr = tx.get("from", "")
                if to_addr and to_addr != entity.name:
                    other_addresses.add(to_addr)
                if from_addr and from_addr != entity.name:
                    other_addresses.add(from_addr)

            results = []
            for addr in list(other_addresses)[:15]:
                label = await client.get_address_name_tag(addr)
                results.append(_DiscoveredEntity(
                    stub=EntityStub(
                        type=EntityType.CRYPTO_WALLET,
                        name=addr,
                        source_id=addr,
                        properties={"name_tag": str(label)},
                        source="etherscan",
                    ),
                    discovered_by=entity,
                    strength=0.6,
                    relationship_type=RelationshipType.OTHER,
                    source="etherscan",
                ))
            return results
        finally:
            await client.close()

    async def _discover_coingecko(self, entity: Entity) -> list[_DiscoveredEntity]:
        """Find crypto assets held by a wallet address."""
        client = CoinGeckoClient(api_key=self._settings.COINGECKO_API_KEY)
        try:
            # Try to get market data for the address (limited without full integration)
            return []
        finally:
            await client.close()

    # ─── WebSocket Emission ───────────────────────────────────────────────────

    async def _emit(self, event_type: WSEventType, job_id: UUID, payload: dict[str, Any]) -> None:
        """Emit a WebSocket event if emitter is configured."""
        if self._ws_emitter:
            event = WSGraphEvent(
                event=event_type,
                job_id=job_id,
                payload=payload,
            )
            try:
                await self._ws_emitter(event)
            except Exception as e:
                logger.warning(f"WS emit failed: {e}")

    # ─── Lifecycle ────────────────────────────────────────────────────────────

    def stop(self) -> None:
        self._stopping = True
