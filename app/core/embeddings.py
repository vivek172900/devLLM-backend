"""
Embedding wrapper using Google Gemini embedding API.
Reads API key fresh from settings — no stale cached credentials.
"""

from __future__ import annotations
import logging
import google.generativeai as genai
from app.core.config import get_settings

logger = logging.getLogger("devllm.core.embeddings")

_configured_key: str | None = None


def _ensure_configured():
    global _configured_key
    settings = get_settings()
    if _configured_key != settings.GEMINI_API_KEY:
        genai.configure(api_key=settings.GEMINI_API_KEY)
        _configured_key = settings.GEMINI_API_KEY
        logger.info(f"✅ Gemini embedding configured — key={settings.GEMINI_API_KEY[:12]}... model={settings.EMBEDDING_MODEL}")


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts using Gemini embedding model."""
    if not texts:
        return []

    _ensure_configured()
    settings = get_settings()
    logger.debug(f"🧠 embed_texts — batch={len(texts)}")

    vectors: list[list[float]] = []
    for text in texts:
        result = genai.embed_content(
            model=settings.EMBEDDING_MODEL,
            content=text,
            task_type="retrieval_document",
        )
        vectors.append(result["embedding"])

    logger.debug(f"✅ Embeddings done — count={len(vectors)} dim={len(vectors[0]) if vectors else 0}")
    return vectors


def embed_query(query: str) -> list[float]:
    """Embed a single query string."""
    _ensure_configured()
    settings = get_settings()
    logger.debug(f"🧠 embed_query: '{query[:80]}'")

    result = genai.embed_content(
        model=settings.EMBEDDING_MODEL,
        content=query,
        task_type="retrieval_query",
    )
    return result["embedding"]
