"""
Phase 6: Log retrieval from OpenSearch via BM25 full-text search.

Returns empty list (not an error) if OpenSearch is unavailable.
"""

from __future__ import annotations
import logging
from app.core.opensearch_client import get_opensearch_client
from app.core.config import get_settings
from app.models.schemas import SourceChunk

settings = get_settings()
logger = logging.getLogger("devllm.retrieval.log")


async def log_retrieve(
    query: str,
    service_filter: str | None = None,
    incident_id: str | None = None,
    top_k: int | None = None,
) -> list[SourceChunk]:
    """
    BM25 full-text search over OpenSearch logs.
    Returns empty list if OpenSearch is not reachable.
    """
    k = top_k or settings.LOG_TOP_K
    logger.debug(f"🔍 Log retrieve | query='{query[:60]}' | service={service_filter} | incident={incident_id} | top_k={k}")

    must_clauses = [{"match": {"message": {"query": query, "fuzziness": "AUTO"}}}]
    filter_clauses = []
    if service_filter:
        filter_clauses.append({"term": {"service_name": service_filter}})
    if incident_id:
        filter_clauses.append({"term": {"incident_id": incident_id}})

    body = {
        "query": {"bool": {"must": must_clauses, "filter": filter_clauses}},
        "size": k,
        "sort": [{"timestamp": {"order": "desc"}}],
    }

    try:
        client = get_opensearch_client()
        logger.debug(f"📡 Querying OpenSearch index '{settings.OPENSEARCH_INDEX}'...")
        response = await client.search(index=settings.OPENSEARCH_INDEX, body=body)
    except Exception as exc:
        logger.warning(f"⚠️  OpenSearch not reachable — skipping log retrieval: {exc}")
        return []

    chunks: list[SourceChunk] = []
    for hit in response["hits"]["hits"]:
        src = hit["_source"]
        text = (
            f"[{src.get('timestamp', '')}] "
            f"[{src.get('level', '').upper()}] "
            f"{src.get('service_name', '')} — "
            f"{src.get('message', '')}"
        )
        chunks.append(
            SourceChunk(
                chunk_id=hit["_id"],
                text=text,
                document_type="log",
                service_name=src.get("service_name", ""),
                source_document="opensearch_logs",
                score=hit["_score"] or 0.0,
                retriever="log",
            )
        )

    logger.info(f"✅ Log retriever returned {len(chunks)} entries")
    return chunks
