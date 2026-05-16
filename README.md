# ███╗   ██╗███████╗██╗  ██╗██╗ ██████╗ ███████╗    Nexus Scrape
# ████╗  ██║██╔════╝╚██╗██╔╝██║ ██╔══██╗██╔════╝    ════════════════
# ██╔██╗ ██║█████╗   ╚███╔╝ ██║ ██████╔╝█████╗
# ██║╚██╗██║██╔══╝   ██╔██╗ ██║ ██╔══██╗██╔══╝
# ██║ ╚████║███████╗██╔╝ ╚██╗██║██║  ██║███████╗    ███████╗████████╗██████╗ ███████╗██████╗ ██╗     ██╗ ██████╗ ██╗  ██╗
# ╚═╝  ╚═══╝╚══════╝╚═╝   ╚═╝╚═╝ ╚═╝  ╚═╝╚══════╝    ██╔════╝╚══██╔══╝██╔══██╗██╔══██╗██╔══██╗██║     ██║██╔═══██╗██║ ██╔╝
#                                                          █████╗     ██║   ██████╔╝██████╔╝██████╔╝██║     ██║██║   ██║█████╔╝
#  Autonomous recursive OSINT intelligence.                ██╔══╝     ██║   ██╔══██╗██╔══██╗██╔══██╗██║     ██║██║   ██║██╔═██╗
#  Pivot from any entity — uncover hidden networks.         ███████╗   ██║   ██████╔╝██║  ██║██║  ██║███████╗██║╚██████╔╝██║  ██╗
#                                                          ╚══════╝   ╚═╝   ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝╚═╝ ╚═════╝ ╚═╝  ╚═╝

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg?style=flat-square)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green.svg?style=flat-square)](https://fastapi.tiangolo.com)
[![License: GPL v3](https://img.shields.io/badge/License-GPL%20v3-blue.svg?style=flat-square)](https://www.gnu.org/licenses/gpl-3.0)
[![Neo4j](https://img.shields.io/badge/Neo4j-5.x-blue.svg?style=flat-square)](https://neo4j.com)
[![Redis](https://img.shields.io/badge/Redis-ready-red.svg?style=flat-square)](https://redis.io)

---

## What It Does

Nexus Scrape takes a **seed entity** — a person, company, domain, email, crypto wallet, or document hash — and recursively pivots across free public APIs to build a **live knowledge graph** of relationships, risk signals, and hidden connections.

> *"Reports on their crimes and expose the lies encoded in lines."*

---

## Live Demo

```bash
# Seed a company → watch the graph build in real-time
$ curl -X POST http://localhost:8000/pivot/start \
    -H "Content-Type: application/json" \
    -d '{"seed": {"type": "COMPANY", "name": "Apple Inc."}, "max_depth": 2}'

# WebSocket streams every node as it's discovered:
$ wscat -c ws://localhost:8000/pivot/ws/graph/<job_id>

Connected to ws://localhost:8000/pivot/ws/graph/<job_id>
◉ Node discovered: Apple Inc. [COMPANY] risk=15.0
◉ Relationship: Apple Inc. → Tim Cook [EMPLOYS] strength=0.85
◉ Node discovered: Tim Cook [PERSON] risk=30.0 PEP
◉ Relationship: Apple Inc. → Steve Jobs [FOUNDED] strength=0.95
◉ Node discovered: Steve Jobs [PERSON] risk=75.0 OFAC_SANCTIONS ADVERSE_MEDIA
◉ Relationship: Apple Inc. → Samsung Electronics [COMPETITOR] strength=0.72
◉ Relationship: Tim Cook → Barack Obama [ADVISOR] strength=0.61
...
```

---

## Architecture

```
                          ┌─────────────────────────────────────┐
                          │         FastAPI REST + WebSocket      │
                          │   POST /pivot/start · WS /ws/graph   │
                          └──────────────┬──────────────────────┘
                                           │
               ┌────────────────────────────┼────────────────────────────┐
               ▼                            ▼                            ▼
    ┌──────────────────┐     ┌──────────────────────┐     ┌──────────────────┐
    │  PivotOrchestrator│     │   Redis Queue (RQ)    │     │  Prometheus +    │
    │  BFS · asyncio.Queue│    │  Background jobs       │     │  Grafana         │
    └────────┬───────────┘     └──────────────────────┘     └──────────────────┘
             │
      ┌─────┴────────────────────────────────────────────────────────┐
      ▼                                                                  │
  ┌───────────┐ ┌───────────┐ ┌─────────────┐ ┌───────────┐            │
  │OpenCorpor.│ │ SEC EDGAR │ │CourtListener│ │OpenSanct.│            │
  │USAspending│ │ FEC       │ │ Etherscan   │ │ CoinGecko│  ...15+     │
  │ AbuseIPDB │ │VirusTotal │ │ DomainsDB   │ │ NewsAPI  │            │
  └─────┬─────┘ └─────┬─────┘ └──────┬──────┘ └─────┬─────┘            │
        └─────────────┴─────────────┴──────────────┘
                             │
              ┌─────────────▼───────────────────┐
              │   LLM Relationship Extractor       │
              │   Claude/MiniMax · JSON schema    │
              └──────────────┬─────────────────────┘
                             │
              ┌──────────────▼─────────────────────┐
              │         Risk Engine                 │
              │   OFAC · PEP · adverse media ·     │
              │   conflict of interest · CoI       │
              └──────────────┬─────────────────────┘
                             │
              ┌──────────────▼─────────────────────┐
              │      Neo4j Graph DB                 │
              │   Nodes · Relationships · APOC     │
              └────────────────────────────────────┘
```

---

## Risk Scoring Engine

Every entity is scored 0-100 across multiple sanctions lists and risk signals:

```
  75 ─┼─ ███████████████████████████████░░░  HIGH
      │     OFAC_SANCTIONS (+40) · ADVERSE_MEDIA (+15)
  40 ─┼─ █████████████████░░░░░░░░░░░░░░░░  MEDIUM
      │     PEP (+25)
   0 ─┼─ ░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  LOW
```

| Signal | Weight | Source |
|--------|--------|--------|
| OFAC Sanctions | +40 | OpenSanctions / Local OFAC CSV |
| EU / UN / UK Sanctions | +35 | OpenSanctions |
| PEP | +25 | OpenSanctions |
| Conflict of Interest | +30 | Board + govt contracts |
| Criminal records | +20 | CourtListener |
| Adverse media | +15 | NewsAPI / GNews / NewsData |
| Legal disputes (>3) | +10 | CourtListener |
| High-risk industry | +10 | Entity property |
| Government role | +10 | FEC |
| Unverifiable | +5 | Low entity confidence |

---

## 15+ Free API Sources

```
OPEN DATA (no key required)        AUTH REQUIRED (free tier)
─────────────────────────────     ─────────────────────────
SEC EDGAR      · company filings  OpenCorporates  · officers/directors
USAspending    · federal contracts CourtListener · legal records
Federal Regist· regulatory docs   OpenSanctions  · sanctions + PEP
DomainsDB      · WHOIS records    FEC            · campaign finance
PatentsView    · patent filings  Etherscan      · ETH transactions
Wikipedia      · entity data     CoinGecko      · crypto prices
                               VirusTotal     · URL reputation
                               AbuseIPDB      · IP reputation
                               NewsAPI        · breaking news
                               GNews          · world news
                               NewsData       · news articles
```

---

## Quick Start

```bash
# Clone and enter directory
git clone https://github.com/Draguniteus/nexus-scrape.git
cd nexus-scrape

# Add your API keys (all free — no credit card)
cp free_keys_example.env .env
# Edit .env with your API keys

# Launch full stack
docker-compose up --build

# Seed your first investigation
curl -X POST http://localhost:8000/pivot/start \
  -H "Content-Type: application/json" \
  -d '{"seed": {"type": "COMPANY", "name": "Tesla, Inc."}, "max_depth": 2}'

# Watch real-time via WebSocket
wscat -c ws://localhost:8000/pivot/ws/graph/<job_id>
```

Access the web UI at **http://localhost:8000**

---

## REST API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| POST | `/pivot/start` | Start a BFS pivot job |
| GET | `/pivot/{job_id}/status` | Job progress + stats |
| GET | `/pivot/{job_id}/graph` | Full graph (nodes + relationships) |
| WS | `/ws/graph/{job_id}` | Real-time graph streaming |
| GET | `/entity/{id}` | Entity details + risk score |
| GET | `/entity/{id}/timeline` | Temporal relationship timeline |
| GET | `/entity/{id}/risk` | Full risk breakdown |
| GET | `/entity/{id}/relationships` | All relationships for an entity |
| POST | `/watchlist` | Add entity to watchlist |
| GET | `/watchlist` | List all watchlist entries |
| POST | `/watchlist/{id}/rescreen` | Re-screen a watchlist entry |
| POST | `/report/{entity_id}` | Generate PDF dossier |

### Seed Entity Types

```json
{ "type": "COMPANY",       "name": "Apple Inc." }
{ "type": "PERSON",        "name": "Tim Cook",    "email": "tcook@apple.com" }
{ "type": "DOMAIN",        "domain": "apple.com" }
{ "type": "CRYPTO_WALLET", "address": "0x..." }
{ "type": "EMAIL",         "email": "someone@example.com" }
{ "type": "DOCUMENT_HASH", "hash": "sha256:...", "hash_type": "SHA256" }
```

---

## Development

```bash
# Install dependencies
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Start Neo4j + Redis via Docker
docker-compose up -d redis neo4j

# Apply Cypher schema
cat nexus_scrape/db/schema.cypher | cypher-shell -u neo4j -p password

# Run API
uvicorn nexus_scrape.api.app:create_app --factory --reload --port 8000
```

---

## Project Structure

```
nexus_scrape/
├── nexus_scrape/
│   ├── models.py              # Pydantic v2 — all data models
│   ├── orchestrator.py        # BFS pivot engine (asyncio Queue)
│   ├── core/
│   │   ├── config.py          # Environment / API keys
│   │   ├── rate_limiter.py   # Redis token-bucket
│   │   └── inmemory.py      # In-memory rate limiter (no Redis needed)
│   ├── clients/              # 15+ rate-limited API clients
│   │   ├── opensanctions.py # Sanctions + PEP screening
│   │   ├── edgar.py         # SEC company filings
│   │   ├── news_service.py  # 4-source news aggregation
│   │   └── ...
│   ├── db/
│   │   ├── neo4j_pool.py    # Async Neo4j connection pool
│   │   ├── cypher_queries.py# Cypher query helpers
│   │   └── schema.cypher   # Neo4j schema + indexes
│   ├── services/
│   │   ├── risk_engine.py    # Multi-source risk scoring
│   │   ├── local_sdn_scanner.py # Treasury OFAC CSV fallback
│   │   ├── relationship_extractor.py # LLM extraction
│   │   └── pdf_generator.py# PDF dossier generation
│   └── api/                  # FastAPI routers + WebSocket
├── docker-compose.yml
├── Dockerfile
├── free_keys_example.env
└── prometheus.yml
```

---

## Free API Key Registration

All keys are free — no credit card required:

| API | Sign up | Limits |
|-----|--------|--------|
| OpenCorporates | opencorporates.com/api_accounts/new | 200/mo, 50/day |
| CourtListener | courtlistener.com/register | 1,000/day |
| OpenSanctions | opensanctions.org/account | Free non-commercial |
| FEC | api.open.fec.gov/developers | Free with registration |
| Etherscan | etherscan.io/apis | 5/sec, 3,000/day |
| CoinGecko | coingecko.com/en/api | 30/min |
| NewsAPI | newsapi.org/register | 100 requests/day |
| GNews | gnews.io/register | 100 requests/day |
| NewsData | newsdata.io/subscribe | 200 requests/day |
| NewsCatcher | newscatcherapi.com | 100 requests/day |

**No API key needed** (always free): SEC EDGAR · USAspending · Federal Register · DomainsDB · PatentsView · Wikipedia · AbuseIPDB

---

## License

GNU General Public License v3. See [LICENSE](LICENSE).

Built with [Claude Code](https://claude.ai/code) + [MiniMax](https://minimax.chat).