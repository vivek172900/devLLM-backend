"""
Phase 2 & 5A: Semantic retrieval from Qdrant.
Supports metadata filtering by service_name and document_type.
"""

from __future__ import annotations
import logging
from qdrant_client.models import Filter, FieldCondition, MatchValue, MatchAny
from app.core.config import get_settings
from app.core.qdrant_client import get_qdrant_client
from app.core.embeddings import embed_query
from app.models.schemas import SourceChunk, DocumentType

settings = get_settings()
logger = logging.getLogger("devllm.retrieval.vector")


async def vector_retrieve(
    query: str,
    top_k: int | None = None,
    service_filter: str | None = None,
    document_types: list[DocumentType] | None = None,
) -> list[SourceChunk]:
    """
    Embed the query, search Qdrant, apply optional metadata filters.
    Returns a ranked list of SourceChunk objects.
    """
    k = top_k or settings.TOP_K_CHUNKS
    logger.debug(f"🔍 Vector retrieve | query='{query[:60]}...' | top_k={k} | service_filter={service_filter} | doc_types={document_types}")

    logger.debug("🧠 Embedding query with BGE-M3...")
    query_vector = embed_query(query)
    logger.debug(f"✅ Query embedded — dim={len(query_vector)}")

    # Build optional filter
    conditions = []
    if service_filter:
        conditions.append(
            FieldCondition(key="service_name", match=MatchValue(value=service_filter))
        )
    if document_types:
        conditions.append(
            FieldCondition(
                key="document_type",
                match=MatchAny(any=[dt.value for dt in document_types]),
            )
        )

    qdrant_filter = Filter(must=conditions) if conditions else None

    logger.debug(f"📡 Searching Qdrant collection '{settings.QDRANT_COLLECTION}' with filter={bool(qdrant_filter)}...")
    client = get_qdrant_client()
    results = await client.search(
        collection_name=settings.QDRANT_COLLECTION,
        query_vector=query_vector,
        limit=k,
        query_filter=qdrant_filter,
        with_payload=True,
    )

    chunks: list[SourceChunk] = []
    for hit in results:
        p = hit.payload or {}
        chunks.append(
            SourceChunk(
                chunk_id=str(hit.id),
                text=p.get("text", ""),
                document_type=p.get("document_type", ""),
                service_name=p.get("service_name", ""),
                source_document=p.get("source_document", ""),
                score=hit.score,
                retriever="vector",
            )
        )
    logger.info(f"✅ Vector retriever returned {len(chunks)} chunks")
    return chunks
