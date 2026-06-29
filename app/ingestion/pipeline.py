"""
Ingestion pipeline: chunk -> extract entities -> embed -> store in Qdrant.
"""

from __future__ import annotations
import logging
from qdrant_client.models import PointStruct
from app.core.config import get_settings
from app.core.qdrant_client import get_qdrant_client
from app.core.embeddings import embed_texts
from app.ingestion.chunker import chunk_document, Chunk
from app.ingestion.entity_extractor import extract_entities
from app.models.schemas import DocumentType

settings = get_settings()
logger = logging.getLogger("devllm.ingestion.pipeline")


async def ingest_document(
    content: str,
    document_type: DocumentType,
    service_name: str,
    source_document: str,
    incident_id: str | None = None,
    version: str | None = None,
    extra_metadata: dict | None = None,
) -> int:
    """
    Full ingestion flow for a single document.
    Returns the number of chunks stored.
    """
    logger.info(f"📥 Ingesting document: '{source_document}' | type={document_type.value} | service={service_name}")

    # 1. Chunk
    logger.debug("🔪 Chunking document...")
    chunks: list[Chunk] = chunk_document(
        content=content,
        document_type=document_type,
        service_name=service_name,
        source_document=source_document,
        incident_id=incident_id,
        version=version,
        extra_metadata=extra_metadata,
    )

    if not chunks:
        logger.warning("⚠️  No chunks produced — document may be too short or empty")
        return 0

    logger.debug(f"✅ Produced {len(chunks)} chunks")

    # 2. Entity extraction (enriches metadata for graph later)
    logger.debug("🔍 Extracting entities from chunks...")
    for chunk in chunks:
        chunk.entities = extract_entities(chunk.text)
    logger.debug(f"✅ Entities extracted across {len(chunks)} chunks")

    # 3. Embed all chunk texts in one batch call
    logger.debug(f"🧠 Embedding {len(chunks)} chunks with BGE-M3...")
    texts = [c.text for c in chunks]
    embeddings = embed_texts(texts)
    logger.debug(f"✅ Embeddings generated — dim={len(embeddings[0]) if embeddings else 0}")

    # 4. Build Qdrant points
    logger.debug("📦 Building Qdrant point structs...")
    points: list[PointStruct] = []
    for chunk, vector in zip(chunks, embeddings):
        payload = {
            "text": chunk.text,
            "document_type": chunk.document_type,
            "service_name": chunk.service_name,
            "source_document": chunk.source_document,
            "incident_id": chunk.incident_id,
            "version": chunk.version,
            "entities": chunk.entities,
            **chunk.extra_metadata,
        }
        points.append(PointStruct(id=chunk.chunk_id, vector=vector, payload=payload))

    # 5. Upsert into Qdrant
    logger.debug(f"⬆️  Upserting {len(points)} points into Qdrant collection '{settings.QDRANT_COLLECTION}'...")
    client = get_qdrant_client()
    await client.upsert(
        collection_name=settings.QDRANT_COLLECTION,
        points=points,
    )
    logger.info(f"✅ Ingestion complete — {len(points)} chunks stored for '{source_document}'")
    return len(points)
