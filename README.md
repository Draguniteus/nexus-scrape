# Nexus Scrape

Autonomous recursive OSINT intelligence platform that pivots from a seed entity across free public APIs to build a live knowledge graph.

## Architecture

- **FastAPI** backend — REST + WebSocket API
- **PivotOrchestrator** — BFS algorithm with asyncio.Queue
- **15+ free API clients** — all with Redis token-bucket rate limiting
- **Neo4j** graph database with APOC procedures + vector similarity
- **Claude/MiniMax** LLM-driven NER + relationship extraction
- **RQ** (Redis Queue) for background pivot jobs
- **Prometheus + Grafana** for observability

## Quick Start

```bash
# 1. Clone / enter directory
cd nexus_scrape

# 2. Copy the key template and fill in your free API keys
cp free_keys_example.env .env
# Edit .env with your API keys (see below)

# 3. Start the full stack
docker-compose up --build

# 4. Verify health
curl http://localhost:8000/health

# 5. Start a pivot job
curl -X POST http://localhost:8000/pivot/start \
  -H "Content-Type: application/json" \
  -d '{"seed": {"type": "COMPANY", "name": "Apple Inc."}, "max_depth": 2, "max_nodes": 100}'

# 6. Watch real-time via WebSocket
wscat -c ws://localhost:8000/pivot/ws/graph/<job_id>
```

## Free API Keys

Register free-tier keys at each service, then add to `.env`:

| API | Sign up | Free limits |
|-----|---------|-------------|
| OpenCorporates | opencorporates.com/api_accounts/new | 200/month, 50/day |
| CourtListener | courtlistener.com/register | 1,000/day |
| OpenSanctions | opensanctions.org/account | Free non-commercial |
| FEC | api.open.fec.gov/developers | Free with registration |
| Etherscan | etherscan.io/apis | 5/sec, 3,000/day |
| CoinGecko | coingecko.com/api | 30/min, 10,000/month |
| VirusTotal | virustotal.com | 500/month, 4/min |
| AbuseIPDB | abuseipdb.com/api | 1,000/day |

**No auth required**: SEC EDGAR, USAspending.gov, Federal Register, DomainsDB.info, PatentsView, Wikipedia

## Seed Entity Types

```json
{"type": "COMPANY", "name": "Apple Inc."}
{"type": "PERSON", "name": "Tim Cook", "email": "tcook@apple.com"}
{"type": "DOMAIN", "domain": "apple.com"}
{"type": "CRYPTO_WALLET", "address": "0x..."}
{"type": "EMAIL", "email": "example@example.com"}
{"type": "DOCUMENT_HASH", "hash": "sha256:...", "hash_type": "SHA256"}
```

## REST Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| POST | `/pivot/start` | Start a pivot job |
| GET | `/pivot/{job_id}/status` | Job progress |
| GET | `/pivot/{job_id}/graph` | Full graph (after completion) |
| GET | `/entity/{id}` | Entity details |
| GET | `/entity/{id}/timeline` | Temporal relationship timeline |
| GET | `/entity/{id}/risk` | Risk breakdown |
| WS | `/pivot/ws/graph/{job_id}` | Real-time graph stream |

## Risk Scoring Formula (0–100)

- OFAC Sanctions match: **+40**
- PEP flag: **+25**
- Adverse media: **+15**
- Criminal records: **+20**
- Legal disputes (>3): **+10**
- High-risk industry: **+10**
- Government role: **+10**
- Conflict of Interest: **+30**

## Development

```bash
# Install locally
pip install -e ".[dev]"

# Run tests
pytest tests/ -v --cov=nexus_scrape

# Apply Neo4j schema (run once after Neo4j is up)
cat nexus_scrape/db/schema.cypher | cypher-shell -u neo4j -p password

# Run API locally (with Redis + Neo4j from docker-compose)
docker-compose up -d redis neo4j
uvicorn nexus_scrape.api.app:create_app --factory --reload --port 8000
```

## Docker Services

| Service | Port | Purpose |
|---------|------|---------|
| api | 8000 | FastAPI REST + WebSocket |
| worker | — | RQ background job processor |
| neo4j | 7474, 7687 | Graph database |
| redis | 6379 | Cache + rate limiting |
| prometheus | 9090 | Metrics collection |
| grafana | 3000 | Metrics dashboards |

## Project Structure

```
nexus_scrape/
├── nexus_scrape/
│   ├── __init__.py
│   ├── models.py           # Pydantic v2 models
│   ├── orchestrator.py     # BFS pivot engine
│   ├── core/
│   │   ├── config.py       # Environment settings
│   │   └── rate_limiter.py # Redis token-bucket
│   ├── clients/           # 15+ API wrappers
│   ├── db/
│   │   ├── neo4j_pool.py   # Async connection pool
│   │   ├── cypher_queries.py
│   │   └── schema.cypher
│   ├── services/
│   │   ├── relationship_extractor.py  # LLM extraction
│   │   └── risk_engine.py             # Risk scoring
│   ├── api/
│   │   ├── app.py          # FastAPI app
│   │   ├── websocket_manager.py
│   │   └── routers/
│   │       ├── pivot.py    # Pivot endpoints
│   │       └── entity.py   # Entity endpoints
│   └── worker/
│       └── tasks.py        # RQ tasks
├── docker-compose.yml
├── Dockerfile
├── free_keys_example.env
└── prometheus.yml
```
