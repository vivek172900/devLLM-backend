"""
OpenSearch client singleton for log storage and retrieval.

Uses opensearch-py[async] which provides AsyncOpenSearch via aiohttp.
Install with: pip install opensearch-py[async]==2.5.0 aiohttp==3.9.5
"""

from __future__ import annotations
import logging
from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger("devllm.core.opensearch")

_client = None


def get_opensearch_client():
    global _client
    if _client is None:
        logger.debug(f"📦 Creating AsyncOpenSearch client — url={settings.OPENSEARCH_URL}")
        try:
            from opensearchpy import AsyncOpenSearch  # type: ignore
        except ImportError:
            # Fallback: some versions expose it under a different path
            from opensearchpy._async.client import AsyncOpenSearch  # type: ignore

        _client = AsyncOpenSearch(
            hosts=[settings.OPENSEARCH_URL],
            http_auth=(settings.OPENSEARCH_USER, settings.OPENSEARCH_PASSWORD),
            use_ssl=settings.OPENSEARCH_URL.startswith("https"),
            verify_certs=False,
            ssl_show_warn=False,
        )
        logger.info("✅ OpenSearch client ready")
    return _client


async def ensure_log_index_exists() -> None:
    """Create log index if missing. Non-fatal — warns and continues if OS unreachable."""
    try:
        client = get_opensearch_client()
        exists = await client.indices.exists(index=settings.OPENSEARCH_INDEX)
        if not exists:
            logger.info(f"📦 Creating OpenSearch index '{settings.OPENSEARCH_INDEX}'...")
            await client.indices.create(
                index=settings.OPENSEARCH_INDEX,
                body={
                    "mappings": {
                        "properties": {
                            "timestamp":    {"type": "date"},
                            "service_name": {"type": "keyword"},
                            "level":        {"type": "keyword"},
                            "message":      {"type": "text"},
                            "trace_id":     {"type": "keyword"},
                            "incident_id":  {"type": "keyword"},
                            "metadata":     {"type": "object", "dynamic": True},
                        }
                    }
                },
            )
            logger.info(f"✅ OpenSearch index '{settings.OPENSEARCH_INDEX}' created")
        else:
            logger.debug(f"✅ OpenSearch index '{settings.OPENSEARCH_INDEX}' already exists")
    except Exception as exc:
        logger.warning(
            f"⚠️  OpenSearch not reachable at startup: {exc}. "
            "Log features will be unavailable until OpenSearch is running."
        )
