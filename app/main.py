"""
DevLLM – Production-Grade Hybrid RAG Backend
FastAPI entry point
"""

import logging 
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import engine, Base, check_db_connection
from app.core.qdrant_client import ensure_collection_exists
from app.core.opensearch_client import ensure_log_index_exists
from app.core.neo4j_client import close_neo4j_driver

from app.api.routes import ingest, logs, query, graph, evaluate

# ── Logging setup ──────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
# Suppress noisy third-party debug logs
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("sentence_transformers").setLevel(logging.WARNING)

logger = logging.getLogger("devllm.main")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ────────────────────────────────────────────────────────────
    logger.info("🚀 DevLLM startup sequence beginning...")

    # PostgreSQL — required; fail fast if not reachable
    logger.debug("📦 Testing PostgreSQL connection...")
    try:
        await check_db_connection()
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("✅ PostgreSQL tables ready")
    except Exception as exc:
        logger.error(f"❌ PostgreSQL connection failed: {exc}")
        logger.error("Set DATABASE_URL in your .env file and make sure PostgreSQL is running.")
        raise

    # Qdrant — required for vector search; warn if not reachable
    try:
        await ensure_collection_exists()
        logger.info("✅ Qdrant collection ready")
    except Exception as exc:
        logger.warning(f"⚠️  Qdrant not reachable at startup: {exc}. Ingest/query will fail until Qdrant is running.")

    # OpenSearch — optional at startup (handled gracefully inside)
    await ensure_log_index_exists()

    logger.info("🎉 DevLLM startup complete — server is ready")
    yield

    # ── Shutdown ────────────────────────────────────────────────────────────
    logger.info("🛑 DevLLM shutting down...")
    await close_neo4j_driver()
    await engine.dispose()
    logger.info("✅ Shutdown complete")


app = FastAPI(
    title="DevLLM API",
    description="Cross-service SRE reasoning platform — Hybrid RAG + Gemini + LangChain",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request timing middleware ──────────────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    logger.debug(f"→ {request.method} {request.url.path}")
    response = await call_next(request)
    elapsed = (time.perf_counter() - start) * 1000
    logger.debug(f"← {request.method} {request.url.path} [{response.status_code}] {elapsed:.1f}ms")
    return response


# ── Routers ────────────────────────────────────────────────────────────────
app.include_router(ingest.router,   prefix="/api/v1")
app.include_router(logs.router,     prefix="/api/v1")
app.include_router(query.router,    prefix="/api/v1")
app.include_router(graph.router,    prefix="/api/v1")
app.include_router(evaluate.router, prefix="/api/v1")

logger.debug("✅ All routers registered")


@app.get("/health", tags=["Health"])
async def health():
    logger.debug("Health check endpoint hit")
    return {"status": "ok", "service": "DevLLM", "version": "1.0.0"}


@app.get("/debug/config", tags=["Debug"])
async def debug_config():
    """Shows what API key and model the server has loaded. Remove in production."""
    s = get_settings()
    return {
        "gemini_key_prefix": s.GEMINI_API_KEY[:16] + "...",
        "gemini_model": s.GEMINI_MODEL,
        "embedding_model": s.EMBEDDING_MODEL,
        "embedding_dim": s.EMBEDDING_DIM,
        "qdrant_url": s.QDRANT_URL,
    }
