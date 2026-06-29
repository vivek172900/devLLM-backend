"""
PostgreSQL async connection via SQLAlchemy + psycopg3.
Reads DATABASE_URL fresh from environment — no lru_cache interference.
"""

from __future__ import annotations
import logging
import os
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text

logger = logging.getLogger("devllm.core.database")

# ── Read URL directly from environment (bypass lru_cache) ─────────────────
# dotenv is loaded by pydantic-settings when Settings() is first instantiated.
# We re-read it here directly to avoid stale cached values.
def _get_db_url() -> str:
    # Try env var first (already loaded by pydantic-settings at import time)
    raw = os.environ.get("DATABASE_URL", "")
    if not raw:
        # Fallback: read .env manually
        env_path = os.path.join(os.path.dirname(__file__), "..", "..", ".env")
        env_path = os.path.normpath(env_path)
        if os.path.exists(env_path):
            with open(env_path) as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("DATABASE_URL="):
                        raw = line.split("=", 1)[1].strip()
                        break
    if not raw:
        raise RuntimeError("DATABASE_URL not set in .env or environment")
    return raw


_raw_url = _get_db_url()

# Convert to psycopg3 async dialect
_async_url = (
    _raw_url
    .replace("postgresql://", "postgresql+psycopg://")
    .replace("postgres://", "postgresql+psycopg://")
)

_host_part = _async_url.split("@")[-1] if "@" in _async_url else _async_url
logger.info(f"📦 Database URL: {_host_part}")

# ── Engine ────────────────────────────────────────────────────────────────
engine = create_async_engine(
    _async_url,
    echo=False,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


class Base(DeclarativeBase):
    pass


# ── Startup health check ──────────────────────────────────────────────────
async def check_db_connection() -> None:
    logger.debug("🔍 Testing PostgreSQL connection...")
    try:
        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT version()"))
            version = result.scalar()
            logger.info(f"✅ PostgreSQL connected — {str(version)[:70]}")
    except Exception as exc:
        logger.error(f"❌ PostgreSQL FAILED: {exc}")
        logger.error(f"   URL: {_host_part}")
        logger.error(f"   Raw URL used: {_raw_url[:40]}...")
        raise


# ── FastAPI session dependency ────────────────────────────────────────────
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
