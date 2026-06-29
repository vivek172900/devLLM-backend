# DevLLM Backend

Production-grade Hybrid RAG backend for cross-service SRE incident reasoning.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| API | FastAPI + Uvicorn |
| LLM | Gemini 2.5 Flash |
| Embeddings | BGE-M3 (1024-dim) |
| Vector DB | Qdrant |
| Knowledge Graph | Neo4j |
| Log Store | OpenSearch |
| Relational DB | PostgreSQL (Neon) |
| Evaluation | RAGAS |

## Project Structure

```
app/
├── main.py                  # FastAPI app + lifespan startup
├── core/                    # Config, DB clients, embeddings
├── ingestion/               # Chunker, entity extractor, pipeline
├── retrieval/               # Vector, Graph, Log retrievers
├── fusion/                  # Context fusion + ranking
├── reasoning/               # Gemini client, CoT prompts, engine
├── graph/                   # Neo4j node/edge builder
├── evaluation/              # RAGAS evaluation
├── models/                  # Pydantic schemas + ORM models
└── api/routes/              # FastAPI route handlers
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/ingest/document` | Ingest a document into Qdrant |
| `POST` | `/api/v1/logs/ingest` | Bulk ingest logs into OpenSearch |
| `POST` | `/api/v1/query/` | Run hybrid RAG query (main endpoint) |
| `POST` | `/api/v1/graph/build` | Upsert nodes/edges into Neo4j |
| `POST` | `/api/v1/evaluate/` | Run RAGAS evaluation on a response |
| `GET` | `/health` | Health check |

## Setup

### 1. Clone and install

```bash
cd devllm-backend
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### 2. Configure environment

```bash
copy .env.example .env
# Fill in your keys in .env
```

### 3. Start infrastructure (Docker)

```bash
# Qdrant
docker run -p 6333:6333 qdrant/qdrant

# Neo4j (with APOC plugin for graph traversal)
docker run -p 7687:7687 -p 7474:7474 \
  -e NEO4J_AUTH=neo4j/password \
  -e NEO4J_PLUGINS='["apoc"]' \
  neo4j:5

# OpenSearch
docker run -p 9200:9200 \
  -e discovery.type=single-node \
  opensearchproject/opensearch:latest
```

### 4. Run the API

```bash
uvicorn app.main:app --reload --port 8000
```

Visit `http://localhost:8000/docs` for the interactive Swagger UI.

## Query Flow

```
POST /api/v1/query/
  → Vector Retrieval (Qdrant, BGE-M3)
  → Graph Retrieval  (Neo4j traversal)
  → Log Retrieval    (OpenSearch BM25)
  → Context Fusion   (weighted ranking)
  → Gemini 2.5 Flash (Chain-of-Thought)
  → Structured response: answer + reasoning trace + root cause + sources
```

## Evaluation

After a query, pass the `trace_id` to `/api/v1/evaluate/` with a ground-truth answer
to get RAGAS scores (Faithfulness, Answer Relevancy, Context Precision, Context Recall).
Scores are persisted in PostgreSQL.
