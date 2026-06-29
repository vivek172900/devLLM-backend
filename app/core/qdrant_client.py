"""Qdrant async client singleton."""

from __future__ import annotations
import logging
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, VectorParams
from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger("devllm.core.qdrant")

_client: AsyncQdrantClient | None = None


def get_qdrant_client() -> AsyncQdrantClient:
    global _client
    if _client is None:
        logger.debug(f"📦 Creating Qdrant client — url={settings.QDRANT_URL}")
        if settings.QDRANT_API_KEY:
            _client = AsyncQdrantClient(
                url=settings.QDRANT_URL,
                api_key=settings.QDRANT_API_KEY,
            )
        else:
            _client = AsyncQdrantClient(url=settings.QDRANT_URL)
        logger.info("✅ Qdrant client ready")
    return _client


async def ensure_collection_exists() -> None:
    """Create the Qdrant collection if it doesn't already exist."""
    client = get_qdrant_client()
    existing = await client.get_collections()
    names = [c.name for c in existing.collections]

    if settings.QDRANT_COLLECTION not in names:
        logger.info(f"📦 Creating Qdrant collection '{settings.QDRANT_COLLECTION}' dim={settings.EMBEDDING_DIM}...")
        await client.create_collection(
            collection_name=settings.QDRANT_COLLECTION,
            vectors_config=VectorParams(
                size=settings.EMBEDDING_DIM,
                distance=Distance.COSINE,
            ),
        )
        logger.info(f"✅ Collection '{settings.QDRANT_COLLECTION}' created")
    else:
        # Check if existing collection has wrong dimension and recreate if needed
        info = await client.get_collection(settings.QDRANT_COLLECTION)
        existing_dim = info.config.params.vectors.size
        if existing_dim != settings.EMBEDDING_DIM:
            logger.warning(f"⚠️  Collection dim mismatch: existing={existing_dim} config={settings.EMBEDDING_DIM} — recreating...")
            await client.delete_collection(settings.QDRANT_COLLECTION)
            await client.create_collection(
                collection_name=settings.QDRANT_COLLECTION,
                vectors_config=VectorParams(
                    size=settings.EMBEDDING_DIM,
                    distance=Distance.COSINE,
                ),
            )
            logger.info(f"✅ Collection '{settings.QDRANT_COLLECTION}' recreated with dim={settings.EMBEDDING_DIM}")
        else:
            logger.debug(f"✅ Qdrant collection '{settings.QDRANT_COLLECTION}' already exists (dim={existing_dim})")
