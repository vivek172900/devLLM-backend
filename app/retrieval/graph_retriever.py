"""
Phase 5B: Graph-guided retrieval from Neo4j.

Gracefully returns empty list if Neo4j is not running.
Uses plain Cypher (no APOC required).
"""

from __future__ import annotations
import re
import logging
from app.models.schemas import SourceChunk

logger = logging.getLogger("devllm.retrieval.graph")


def _extract_service_hints(query: str) -> list[str]:
    """Extract capitalised tokens and known service-suffix words from the query."""
    tokens = re.findall(r"\b[A-Za-z][a-z]*(?:Service|API|Worker|DB|Cache|Gateway|Queue|Proxy)?\b", query)
    return list({t.lower() for t in tokens if len(t) > 3})


async def graph_retrieve(query: str, depth: int = 2) -> list[SourceChunk]:
    """
    Traverse Neo4j up to `depth` hops from matched service nodes.
    Returns an empty list (not an error) if Neo4j is unavailable.
    """
    hints = _extract_service_hints(query)
    logger.debug(f"🔍 Graph retrieve | hints={hints} | depth={depth}")

    if not hints:
        logger.debug("⚠️  No service hints found — skipping graph retrieval")
        return []

    try:
        from app.core.neo4j_client import get_neo4j_driver
        driver = get_neo4j_driver()
    except Exception as exc:
        logger.warning(f"⚠️  Neo4j driver unavailable — skipping graph retrieval: {exc}")
        return []

    results: list[SourceChunk] = []

    try:
        async with driver.session() as session:
            for hint in hints[:5]:
                logger.debug(f"🕸️  Querying Neo4j for hint='{hint}'...")
                # Plain Cypher — no APOC dependency
                cypher = """
                MATCH (s)-[r]-(t)
                WHERE toLower(s.name) CONTAINS $hint
                RETURN s.name AS source, type(r) AS rel, t.name AS target
                LIMIT 30
                """
                try:
                    result = await session.run(cypher, hint=hint)
                    async for record in result:
                        src = record.get("source") or ""
                        rel = record.get("rel") or ""
                        tgt = record.get("target") or ""
                        if src and tgt:
                            text = f"{src} --[{rel}]--> {tgt}"
                            results.append(
                                SourceChunk(
                                    chunk_id=f"graph:{src}:{rel}:{tgt}",
                                    text=text,
                                    document_type="dependency",
                                    service_name=src,
                                    source_document="neo4j_graph",
                                    score=1.0,
                                    retriever="graph",
                                )
                            )
                except Exception as exc:
                    logger.warning(f"⚠️  Neo4j query failed for hint='{hint}': {exc}")
    except Exception as exc:
        logger.warning(f"⚠️  Neo4j session error — skipping graph retrieval: {exc}")
        return []

    # Deduplicate
    seen: set[str] = set()
    unique: list[SourceChunk] = []
    for c in results:
        if c.chunk_id not in seen:
            seen.add(c.chunk_id)
            unique.append(c)

    logger.info(f"✅ Graph retriever returned {len(unique)} relationships")
    return unique
