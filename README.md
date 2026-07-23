# DevLLM — Production-Grade Hybrid RAG Backend

> Cross-service SRE reasoning platform powered by Hybrid RAG + Gemini 2.5 Flash

DevLLM diagnoses software incidents by reasoning across architecture documents, API specifications, runbooks, Jira tickets, postmortems, deployment records, service dependency graphs, and operational logs — all in a single query.
The current project also includes a full DevOps delivery layer with Docker Compose, Terraform scaffolding, Kubernetes manifests, GitHub Actions CI/CD, Prometheus, and Grafana.

---

## Table of Contents

1. [Project Vision](#1-project-vision)
2. [Tech Stack](#2-tech-stack)
3. [System Architecture](#3-system-architecture)
4. [How It Works](#4-how-it-works)
5. [Project Structure](#5-project-structure)
6. [API Reference](#6-api-reference)
7. [Prerequisites](#7-prerequisites)
8. [Docker — Start All Services](#8-docker--start-all-services)
9. [Backend Setup](#9-backend-setup)
10. [Running the Server](#10-running-the-server)
11. [Seeding Sample Data](#11-seeding-sample-data)
12. [Environment Variables](#12-environment-variables)
13. [Debug & Verification](#13-debug--verification)
14. [Data Flow Diagrams](#14-data-flow-diagrams)
15. [Infrastructure as Code](#15-infrastructure-as-code)
16. [Monitoring & Observability](#16-monitoring--observability)

---

## 1. Project Vision

DevLLM is a cross-service reasoning platform for Software Reliability Engineering (SRE).
It extends the idea of cross-machine reasoning into cross-service reasoning —
the system diagnoses software incidents by reasoning across all operational knowledge simultaneously.

**Core capability:** Given an incident question like *"Why is PaymentService returning 503 errors?"*,
DevLLM retrieves relevant architecture docs, runbooks, postmortems, logs, and dependency graph paths,
fuses them together, and uses Gemini to produce a structured root cause analysis with actionable resolution steps.

---

## 2. Tech Stack

| Layer | Technology |
|-------|-----------|
| API Framework | FastAPI + Uvicorn |
| LLM | Gemini 2.5 Flash (via google-generativeai) |
| Embeddings | Gemini Embedding API (`gemini-embedding-001`, 3072-dim) |
| Vector Database | Qdrant |
| Knowledge Graph | Neo4j |
| Log Store | OpenSearch |
| Relational DB | PostgreSQL 16 (via psycopg3 + SQLAlchemy async) |
| Evaluation | Custom Gemini-based RAGAS-style scoring |
| Deployment | Docker Compose, Terraform scaffold, Kubernetes manifests |
| CI/CD | GitHub Actions |
| Observability | Prometheus, Grafana, application `/metrics` endpoint |

---

## 3. System Architecture

```
                    ┌─────────────────────────────────────┐
                    │           FastAPI Backend             │
                    │         (app.main — port 8000)        │
                    └──────────────┬──────────────────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
              ▼                    ▼                    ▼
    ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
    │  POST /ingest   │  │  POST /query/   │  │  POST /graph    │
    │  /document      │  │  (main RAG      │  │  /build         │
    │                 │  │   pipeline)     │  │                 │
    └────────┬────────┘  └────────┬────────┘  └────────┬────────┘
             │                   │                     │
             ▼                   ▼                     ▼
    ┌─────────────────┐  ┌───────────────────────────────────────┐
    │ Ingestion Pipeline│  │          Query Pipeline               │
    │                 │  │                                       │
    │ 1. Chunk doc    │  │ 1. Embed query (Gemini API)           │
    │ 2. Extract      │  │ 2. Vector search → Qdrant             │
    │    entities     │  │ 3. Graph traversal → Neo4j            │
    │ 3. Embed chunks │  │ 4. Log search → OpenSearch            │
    │    (Gemini API) │  │5. Fuse + rank context                 │
    │ 4. Upsert →     │  │ 6. Gemini reasoning (CoT)             │
    │    Qdrant       │  │ 7. Parse structured response          │
    └─────────────────┘  │ 8. Persist trace → PostgreSQL         │
                         └───────────────────────────────────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
              ▼                    ▼                    ▼
    ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
    │     Qdrant      │  │     Neo4j       │  │   OpenSearch    │
    │  Vector Store   │  │ Knowledge Graph │  │   Log Store     │
    │  (port 6333)    │  │  (port 7687)    │  │  (port 9200)    │
    └─────────────────┘  └─────────────────┘  └─────────────────┘
                                   │
                         ┌─────────────────┐
                         │   PostgreSQL    │
                         │  Reasoning      │
                         │  Traces + Eval  │
                         │  (port 5432)    │
                         └─────────────────┘
```

---

## 4. How It Works

### Phase 1 — Document Ingestion

When you call `POST /api/v1/ingest/document`:

1. **Chunking** — Document is split using type-aware strategies:
   - Architecture docs → split by service section headers
   - API docs → split by HTTP endpoint blocks
   - Runbooks → split by numbered procedure steps
   - All others → sliding window (500–800 tokens, 150 token overlap)

2. **Entity Extraction** — Regex-based extraction of service names, incident IDs, and version tags from each chunk (used to auto-populate Neo4j)

3. **Embedding** — Each chunk is embedded using `models/gemini-embedding-001` (3072-dim vectors)

4. **Storage** — Chunk text + embedding + metadata stored in Qdrant with fields: `service_name`, `document_type`, `source_document`, `incident_id`, `version`, `entities`

### Phase 2 — Query Pipeline

When you call `POST /api/v1/query/`:

1. **Query Embedding** — The question is embedded using `gemini-embedding-001`

2. **Parallel Retrieval** — Three retrievers run simultaneously:
   - **Vector Retriever** (Qdrant) — cosine similarity search with optional service/doc-type filters
   - **Graph Retriever** (Neo4j) — extracts service hints from query, traverses dependency graph up to 2 hops
   - **Log Retriever** (OpenSearch) — BM25 full-text search on operational logs

3. **Context Fusion** — Results merged, deduplicated, and ranked by weighted score:
   - Vector chunks: weight 1.0
   - Log entries: weight 0.85
   - Graph relationships: weight 0.7

4. **Gemini Reasoning** — Fused context sent to Gemini 2.5 Flash with a Chain-of-Thought system prompt that structures output into:
   - Reasoning Trace (step-by-step analysis)
   - Root Cause
   - Affected Services
   - Answer

5. **Persistence** — Full reasoning trace stored in PostgreSQL for audit and reuse

### Phase 3 — Evaluation

`POST /api/v1/evaluate/` scores a prior query using Gemini-based metrics:
- **Faithfulness** — Are answer claims grounded in retrieved context?
- **Answer Relevancy** — Does the answer address the question?
- **Context Precision** — Are retrieved contexts relevant?
- **Context Recall** — Do contexts contain the ground truth information?

---

## 5. Project Structure

```
devllm-backend/
├── app/
│   ├── main.py                    # FastAPI app, startup, middleware, routers
│   ├── api/routes/
│   │   ├── ingest.py              # POST /ingest/document
│   │   ├── logs.py                # POST /logs/ingest
│   │   ├── query.py               # POST /query/
│   │   ├── graph.py               # POST /graph/build
│   │   └── evaluate.py            # POST /evaluate/
│   ├── core/
│   │   ├── config.py              # Pydantic settings from .env
│   │   ├── database.py            # PostgreSQL async engine (psycopg3)
│   │   ├── embeddings.py          # Gemini embedding API wrapper
│   │   ├── qdrant_client.py       # Qdrant async client + collection management
│   │   ├── neo4j_client.py        # Neo4j async driver
│   │   └── opensearch_client.py   # OpenSearch async client
│   ├── ingestion/
│   │   ├── chunker.py             # Document-type-aware chunking
│   │   ├── entity_extractor.py    # Regex entity extraction
│   │   └── pipeline.py            # Chunk → embed → store pipeline
│   ├── retrieval/
│   │   ├── vector_retriever.py    # Qdrant semantic search
│   │   ├── graph_retriever.py     # Neo4j Cypher traversal
│   │   └── log_retriever.py       # OpenSearch BM25 search
│   ├── fusion/
│   │   └── context_fusion.py      # Merge, rank, deduplicate context
│   ├── reasoning/
│   │   ├── engine.py              # Full RAG pipeline orchestration
│   │   ├── gemini_client.py       # Gemini generation client
│   │   └── prompts.py             # CoT system prompt + query prompt builder
│   ├── evaluation/
│   │   └── ragas_eval.py          # Gemini-based evaluation metrics
│   └── models/
│       ├── schemas.py             # Pydantic API schemas
│       └── db_models.py           # SQLAlchemy ORM models
├── tests/
│   └── sample_data/
│       ├── documents.json         # 19 sample SRE documents (5 services)
│       └── queries.json           # 8 test queries for end-to-end testing
├── seed_data.py                   # CLI: ingest docs, build graph, run queries
├── test_gemini.py                 # Verify Gemini API key works
├── check_models.py                # List available Gemini models
├── requirements.txt               # Pinned Python dependencies
├── .env.example                   # Template for environment variables
└── README.md                      # This file
```

---

## 6. API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check |
| `GET` | `/debug/config` | Show loaded config (key prefix, model names) |
| `POST` | `/api/v1/ingest/document` | Ingest a document into Qdrant |
| `POST` | `/api/v1/logs/ingest` | Bulk ingest log entries into OpenSearch |
| `POST` | `/api/v1/query/` | Run full hybrid RAG query |
| `POST` | `/api/v1/graph/build` | Upsert nodes/edges into Neo4j |
| `POST` | `/api/v1/evaluate/` | Run RAGAS-style evaluation |

Full interactive docs: **http://127.0.0.1:8000/docs**

---

## 7. Prerequisites

- **Python 3.10+**
- **Docker Desktop** (for PostgreSQL, Qdrant, Neo4j, OpenSearch)
- **Gemini API key** — get one free at https://aistudio.google.com/app/apikey

---

## 8. Docker — Start All Services

### Local orchestration with Docker Compose

Use this for the full local stack: backend, PostgreSQL, Qdrant, Neo4j, OpenSearch, Prometheus, and Grafana.

```powershell
docker compose up --build
```

Then open:

- Backend docs: http://localhost:8000/docs
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000

Grafana credentials:

- Username: `admin`
- Password: `admin`

Run each command once to create the containers if you are following the legacy manual flow. For the current project, prefer `docker compose up --build` or `docker compose up -d --build`.

### PostgreSQL 16
```powershell
docker run -d `
  --name postgres-db `
  -e POSTGRES_USER=postgres `
  -e POSTGRES_PASSWORD=postgres `
  -e POSTGRES_DB=devllm `
  -e POSTGRES_HOST_AUTH_METHOD=trust `
  -p 5432:5432 `
  postgres:16
```

### Qdrant
```powershell
docker run -d `
  --name devllm-qdrant `
  -p 6333:6333 `
  qdrant/qdrant
```

### Neo4j 5
```powershell
docker run -d `
  --name devllm-neo4j `
  -e NEO4J_AUTH=neo4j/password `
  -p 7687:7687 `
  -p 7474:7474 `
  neo4j:5
```

### OpenSearch
```powershell
docker run -d `
  --name devllm-opensearch `
  -e discovery.type=single-node `
  -e DISABLE_SECURITY_PLUGIN=true `
  -p 9200:9200 `
  opensearchproject/opensearch:2.13.0
```

### Verify all containers are running
```powershell
docker ps
```

Expected output — 4 containers with STATUS `Up`:
```
postgres-db        Up    0.0.0.0:5432->5432/tcp
devllm-qdrant      Up    0.0.0.0:6333->6333/tcp
devllm-neo4j       Up    0.0.0.0:7687->7687/tcp, 0.0.0.0:7474->7474/tcp
devllm-opensearch  Up    0.0.0.0:9200->9200/tcp
```

### Stop all containers
```powershell
docker stop postgres-db devllm-qdrant devllm-neo4j devllm-opensearch
```

### Start all containers (legacy manual flow after a restart)
```powershell
docker start postgres-db devllm-qdrant devllm-neo4j devllm-opensearch
```

### Remove all containers (full reset)
```powershell
docker stop postgres-db devllm-qdrant devllm-neo4j devllm-opensearch
docker rm -v postgres-db devllm-qdrant devllm-neo4j devllm-opensearch
```

---

## 9. Backend Setup

### Step 1 — Create virtual environment
```powershell
cd "C:\path\to\devllm-backend"
C:\Users\<you>\AppData\Local\Programs\Python\Python310\python.exe -m venv venv
venv\Scripts\Activate.ps1
```

### Step 2 — Install PyTorch (CPU) first
```powershell
pip install torch==2.4.1 --index-url https://download.pytorch.org/whl/cpu
```

### Step 3 — Install all dependencies
```powershell
pip install typing-extensions==4.12.2
pip install -r requirements.txt
```

### Step 4 — Configure environment
```powershell
copy .env.example .env
```

Edit `.env` and set your Gemini API key:
```
GEMINI_API_KEY=your-key-here
```

### Step 5 — Verify Gemini API key
```powershell
python test_gemini.py
```

All 4 tests should print `PASS`.

---

## 10. Running the Server

```powershell
# Set the API key in the current terminal session (overrides any system env var)
$env:GEMINI_API_KEY = "your-gemini-api-key"

# Start the development server
uvicorn app.main:app --reload --port 8000
```

### Expected startup output
```
🚀 DevLLM startup sequence beginning...
✅ PostgreSQL connected — PostgreSQL 16.x ...
✅ PostgreSQL tables ready
✅ Qdrant collection ready
✅ OpenSearch index ready
🎉 DevLLM startup complete — server is ready
```

Visit **http://127.0.0.1:8000/docs** for the Swagger UI.

---

## 11. Seeding Sample Data

The seed script ingests 19 documents across 5 services and builds the Neo4j dependency graph.

**Open a second terminal** (with venv activated):

```powershell
$env:GEMINI_API_KEY = "your-gemini-api-key"

# Ingest all documents + build graph + run all 8 test queries
python seed_data.py

# Ingest only
python seed_data.py ingest

# Run all queries only
python seed_data.py query

# Run a single query by ID (Q1 through Q8)
python seed_data.py query Q1
python seed_data.py query Q5
```

### Sample queries included in queries.json

| ID | Question |
|----|----------|
| Q1 | Why is PaymentService returning 503 errors? |
| Q2 | OrderService circuit breaker keeps opening |
| Q3 | What happened during incident INC-2041? |
| Q4 | How do we prevent inventory overselling? |
| Q5 | Customer never received confirmation email — which services? |
| Q6 | Notifications delayed 30 min during peak hours |
| Q7 | What changed in PaymentService v2.3.0 API? |
| Q8 | If payments_db goes down, which services are impacted? |

---

## 12. Environment Variables

Copy `.env.example` to `.env` and fill in your values.

| Variable | Description | Default |
|----------|-------------|---------|
| `GEMINI_API_KEY` | Google AI Studio API key | — (required) |
| `GEMINI_MODEL` | Gemini generation model | `gemini-2.5-flash` |
| `EMBEDDING_MODEL` | Gemini embedding model | `models/gemini-embedding-001` |
| `EMBEDDING_DIM` | Embedding vector dimension | `3072` |
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://postgres:postgres@127.0.0.1:5432/devllm` |
| `QDRANT_URL` | Qdrant server URL | `http://localhost:6333` |
| `QDRANT_COLLECTION` | Qdrant collection name | `devllm_chunks` |
| `NEO4J_URI` | Neo4j bolt URI | `bolt://localhost:7687` |
| `NEO4J_USER` | Neo4j username | `neo4j` |
| `NEO4J_PASSWORD` | Neo4j password | `password` |
| `OPENSEARCH_URL` | OpenSearch URL | `http://localhost:9200` |
| `OPENSEARCH_INDEX` | OpenSearch log index | `devllm_logs` |
| `TOP_K_CHUNKS` | Max vector results per query | `10` |
| `LOG_TOP_K` | Max log results per query | `5` |

---

## 13. Debug & Verification

### Check what config the server loaded
```powershell
python -c "import httpx; print(httpx.get('http://127.0.0.1:8000/debug/config').json())"
```

### Test Gemini API key directly
```powershell
python test_gemini.py
```

### List available Gemini models for your key
```powershell
python check_models.py
```

### Test PostgreSQL connection
```powershell
docker exec postgres-db psql -U postgres -d devllm -c "SELECT version();"
```

### Check Qdrant collection
```powershell
python -c "import httpx; print(httpx.get('http://localhost:6333/collections').json())"
```

### Check Neo4j browser
Open: **http://localhost:7474** — login with `neo4j / password`

### Check OpenSearch index
```powershell
python -c "import httpx; print(httpx.get('http://localhost:9200/devllm_logs').json())"
```

---

## 14. Data Flow Diagrams

---

## 15. Infrastructure as Code

Terraform scaffold lives in [infra/](infra/).

Current status:

- AWS provider scaffolded
- No resources defined yet
- Ready for the next deployment target to be added

Initialize with:

```powershell
cd infra
terraform init
```

---

## 16. Monitoring & Observability

The observability stack lives under [monitoring/](monitoring/).

Included out of the box:

- FastAPI `/metrics` endpoint with request count and latency histograms
- Prometheus scrape config for the backend
- Prometheus alert rules for backend uptime, 5xx rate, and p95 latency
- Grafana datasource provisioning for Prometheus
- A starter Grafana dashboard for request rate, latency, and health

Open the local observability tools at:

- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000

Dashboard and alert tuning are the natural next step once this stack is deployed in a real environment.

### Ingestion Flow
```
Document Text
      │
      ▼
 Chunker (type-aware splitting)
      │
      ├──► Entity Extractor (regex)
      │
      ▼
 Gemini Embedding API
 (models/gemini-embedding-001)
      │
      ▼
 Qdrant Upsert
 (chunk_id, vector, payload)
```

### Query Flow
```
User Question
      │
      ├──────────────────────────────────────────────┐
      │                                              │
      ▼                                              ▼
Gemini Embedding                            Extract service hints
      │                                              │
      ▼                                              ▼
 Qdrant Search                              Neo4j Cypher Query
 (cosine similarity)                        (dependency traversal)
      │                                              │
      │                              OpenSearch BM25 │
      │                              (log search)    │
      │                                              │
      └──────────────┬───────────────────────────────┘
                     │
                     ▼
              Context Fusion
         (deduplicate + weighted rank)
                     │
                     ▼
          Gemini 2.5 Flash
          (Chain-of-Thought prompt)
                     │
                     ▼
         Structured Response
         ├── Reasoning Trace
         ├── Root Cause
         ├── Affected Services
         └── Answer
                     │
                     ▼
          PostgreSQL (persist trace)
```
