// ═══════════════════════════════════════════════════════════════════════════
// Nexus Scrape — Neo4j Cypher Schema
// Full constraints, indexes, and APOC procedures
// ═══════════════════════════════════════════════════════════════════════════

// ─── Node Constraints ────────────────────────────────────────────────────────

// Unique ID for every entity node
CREATE CONSTRAINT entity_id_unique IF NOT EXISTS
FOR (e:Entity) REQUIRE e.id IS UNIQUE;

// Entity type + name uniqueness (prevents duplicate company/person names)
CREATE CONSTRAINT entity_type_name_unique IF NOT EXISTS
FOR (e:Entity) REQUIRE (e.type, e.name) IS UNIQUE;

// ─── Indexes ────────────────────────────────────────────────────────────────────

// Type-specific indexes for fast lookups
CREATE INDEX entity_type IF NOT EXISTS
FOR (e:Entity) ON (e.type);

// Risk score index for filtering
CREATE INDEX entity_risk_score IF NOT EXISTS
FOR (e:Entity) ON (e.risk_score);

// Source index for provenance
CREATE INDEX entity_source IF NOT EXISTS
FOR (e:Entity) ON (e.source);

// Timestamp index for temporal queries
CREATE INDEX entity_created_at IF NOT EXISTS
FOR (e:Entity) ON (e.created_at);

// ─── Vector Index (semantic similarity) ──────────────────────────────────────
// NOTE: Requires Neo4j 4.4+ with vector search plugin, or AuraDS
// For local/community Neo4j, fallback to cosine similarity via APOC

// Full-text index for entity search
CREATE FULLTEXT INDEX entity_search IF NOT EXISTS
FOR (e:Entity) ON (e.name, e.aliases);

// ─── Relationship Types ───────────────────────────────────────────────────────
// All relationship types used in the graph
// :OWNS, :EMPLOYS, :CONTRACTS, :SUBSIDIARY, :BOARD_MEMBER, :SHAREHOLDER,
// :PARTNER, :FAMILY, :SANCTIONED, :PEP, :ADVERSE_MEDIA, :IDENTIFIES,
// :HOSTS, :REGISTERED, :FILED, :DONATED, :GRANTED, :OTHER

// ─── Node Labels (additional) ────────────────────────────────────────────────
// :COMPANY, :PERSON, :EMAIL, :DOMAIN, :CRYPTO_WALLET, :DOCUMENT_HASH,
// :IP_ADDRESS, :PHONE_NUMBER (sub-labels for type-specific queries)

// ─── Temporal Index ───────────────────────────────────────────────────────────
CREATE INDEX entity_inception IF NOT EXISTS
FOR (e:Entity) ON (e.inception_date);

// ─── APOC Procedures Used ────────────────────────────────────────────────────
// apoc.merge.node — idempotent entity upsert
// apoc.create.add_labels — dynamic label assignment
// apoc.path.subgraphAll — subgraph extraction for reports
// apoc.algo.cosineSimilarity — vector similarity (fallback when no vector index)
// apoc.trigger.install — future: real-time risk scoring on entity updates
// apoc.export.csv — CSV export for PDF reports
// apoc.load.json — JSON import for bulk API data

// ─── Entity Merge Query (idempotent upsert) ───────────────────────────────────
/*
:param entity_id => UUID
:param type => "COMPANY"
:param name => "Apple Inc."
:param aliases => ["Apple Computer", "Apple"]
:param source => "edgar"
:param source_id => "0000320193"
:param properties => {}
*/

MERGE (e:Entity {id: $entity_id})
SET e.type = $type,
    e.name = $name,
    e.aliases = coalesce($aliases, []),
    e.source = $source,
    e.source_id = $source_id,
    e.properties = coalesce($properties, {}),
    e.risk_score = coalesce(e.risk_score, 0.0),
    e.confidence = coalesce(e.confidence, 0.0),
    e.sanctions_flag = coalesce(e.sanctions_flag, false),
    e.pep_flag = coalesce(e.pep_flag, false),
    e.created_at = coalesce(e.created_at, timestamp()),
    e.updated_at = timestamp()
WITH e
CALL apoc.create.add_labels(e, [$type]) YIELD node
RETURN node;

// ─── Relationship Merge Query ───────────────────────────────────────────────
/*
:source_id => UUID
:target_id => UUID
:rel_type => "SHAREHOLDER"
:strength => 0.85
:evidence => "Filed Form 4 on 2024-01-15"
:temporal_start => "2024-01-15"
:temporal_end => null
:source => "edgar"
*/

MATCH (s:Entity {id: $source_id})
MATCH (t:Entity {id: $target_id})
MERGE (s)-[r:SHAREHOLDER {id: randomUUID()}]->(t)
SET r.strength = $strength,
    r.evidence = $evidence,
    r.temporal_start = $temporal_start,
    r.temporal_end = $temporal_end,
    r.source = $source,
    r.created_at = timestamp()
RETURN r;

// ─── Similarity Search (cosine fallback) ─────────────────────────────────────
/*
:embedding_vector => [0.123, ...]
:threshold => 0.80
*/

WITH $embedding_vector AS target
MATCH (e:Entity)
WHERE e.embedding IS NOT NULL
WITH e, apoc.algo.cosineSimilarity(e.embedding, target) AS sim
WHERE sim >= $threshold
RETURN e, sim
ORDER BY sim DESC
LIMIT 25;

// ─── Risk-based Subgraph Query ────────────────────────────────────────────────
MATCH (e:Entity)
WHERE e.risk_score >= 50
MATCH path = (e)-[*1..2]-(connected)
RETURN path, e.risk_score
LIMIT 100;

// ─── Temporal Timeline ────────────────────────────────────────────────────────
MATCH (e:Entity {id: $entity_id})-[r]-(other)
WHERE r.temporal_start IS NOT NULL
RETURN other.name AS entity, r.temporal_start AS start, r.temporal_end AS end,
       type(r) AS relationship, r.strength AS strength
ORDER BY r.temporal_start;
