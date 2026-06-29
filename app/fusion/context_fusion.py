"""
Phase 5 / Final Flow: Context Fusion Layer.

Merges results from all three retrievers, deduplicates, and ranks them
so the most relevant context is presented to Gemini first.
"""

from __future__ import annotations
import logging
from app.models.schemas import SourceChunk

logger = logging.getLogger("devllm.fusion")


def fuse_context(
    vector_chunks: list[SourceChunk],
    graph_chunks: list[SourceChunk],
    log_chunks: list[SourceChunk],
    max_chunks: int = 20,
) -> list[SourceChunk]:
    """
    Merge and rank chunks from all retrievers.

    Ranking strategy:
    - Vector chunks carry cosine similarity scores (0-1).
    - Graph chunks are structural evidence (fixed score 1.0 but lower weight).
    - Log chunks carry BM25 scores (normalised to 0-1).

    We apply per-source weights then sort descending.
    """
    WEIGHTS = {"vector": 1.0, "graph": 0.7, "log": 0.85}

    all_chunks = vector_chunks + graph_chunks + log_chunks
    logger.debug(f"🔀 Fusing context | vector={len(vector_chunks)} graph={len(graph_chunks)} log={len(log_chunks)} total={len(all_chunks)}")

    # Normalise log BM25 scores to 0-1
    log_scores = [c.score for c in log_chunks if c.score > 0]
    log_max = max(log_scores, default=1.0)
    for c in all_chunks:
        if c.retriever == "log" and log_max > 0:
            c.score = c.score / log_max

    # Apply weights
    weighted: list[tuple[float, SourceChunk]] = []
    seen_ids: set[str] = set()
    for c in all_chunks:
        if c.chunk_id in seen_ids:
            continue
        seen_ids.add(c.chunk_id)
        w_score = c.score * WEIGHTS.get(c.retriever, 1.0)
        weighted.append((w_score, c))

    weighted.sort(key=lambda x: x[0], reverse=True)
    result = [c for _, c in weighted[:max_chunks]]
    logger.info(f"✅ Fusion complete — {len(result)} chunks selected (max={max_chunks})")
    return result


def build_context_string(chunks: list[SourceChunk]) -> str:
    """Format fused chunks into the prompt context block."""
    parts: list[str] = []
    for i, chunk in enumerate(chunks, 1):
        header = f"[{i}] Source: {chunk.source_document} | Type: {chunk.document_type} | Service: {chunk.service_name} | Retriever: {chunk.retriever}"
        parts.append(f"{header}\n{chunk.text}")
    return "\n\n---\n\n".join(parts)
