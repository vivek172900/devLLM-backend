"""
Core reasoning engine.

Orchestrates the full production query flow:
  Query -> Vector + Graph + Log retrieval -> Fusion -> Gemini -> Parse output -> Store trace
"""

from __future__ import annotations
import re
import uuid
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import QueryRequest, QueryResponse, SourceChunk, DocumentType
from app.models.db_models import ReasoningTrace
from app.retrieval.vector_retriever import vector_retrieve
from app.retrieval.graph_retriever import graph_retrieve
from app.retrieval.log_retriever import log_retrieve
from app.fusion.context_fusion import fuse_context, build_context_string
from app.reasoning.gemini_client import generate
from app.reasoning.prompts import build_query_prompt

logger = logging.getLogger("devllm.reasoning.engine")


def _parse_gemini_response(text: str) -> dict:
    """Extract structured fields from the CoT response."""

    def _extract(pattern: str, default: str = "") -> str:
        m = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        return m.group(1).strip() if m else default

    reasoning = _extract(r"## Reasoning Trace\s*(.*?)(?=## Root Cause|$)")
    root_cause = _extract(r"## Root Cause\s*(.*?)(?=## Affected Services|$)")
    affected_raw = _extract(r"## Affected Services\s*(.*?)(?=## Answer|$)")
    answer = _extract(r"## Answer\s*(.*?)$")

    affected_services = [s.strip() for s in re.split(r"[,\n]+", affected_raw) if s.strip()]

    return {
        "reasoning_trace": reasoning or text,
        "root_cause": root_cause or None,
        "affected_services": affected_services,
        "answer": answer or text,
    }


async def run_query(request: QueryRequest, db: AsyncSession) -> QueryResponse:
    """Execute the full hybrid RAG pipeline and return a structured response."""
    logger.info(f"🚀 Query received: '{request.question[:80]}...'")

    # ── Parallel retrieval ──────────────────────────────────────────────────
    import asyncio
    logger.debug("⚡ Launching parallel retrieval (vector + graph + log)...")

    doc_types = request.document_types or None

    vector_task = vector_retrieve(
        query=request.question,
        top_k=request.top_k,
        service_filter=request.service_filter,
        document_types=doc_types,
    )
    graph_task = graph_retrieve(query=request.question)
    log_task = log_retrieve(
        query=request.question,
        service_filter=request.service_filter,
    )

    vector_chunks, graph_chunks, log_chunks = await asyncio.gather(
        vector_task, graph_task, log_task
    )
    logger.debug(f"✅ Retrieval done — vector={len(vector_chunks)} graph={len(graph_chunks)} log={len(log_chunks)}")

    # ── Fusion ──────────────────────────────────────────────────────────────
    logger.debug("🔀 Fusing context...")
    fused: list[SourceChunk] = fuse_context(vector_chunks, graph_chunks, log_chunks)
    context_str = build_context_string(fused)
    logger.debug(f"✅ Context built — {len(fused)} chunks, ~{len(context_str)} chars")

    # ── Gemini reasoning ────────────────────────────────────────────────────
    logger.debug("🤖 Sending prompt to Gemini 2.5 Flash...")
    prompt = build_query_prompt(question=request.question, context=context_str)
    raw_response = await generate(prompt)
    logger.debug(f"✅ Gemini responded — {len(raw_response)} chars")

    # ── Parse structured output ─────────────────────────────────────────────
    logger.debug("🔎 Parsing Gemini structured response...")
    parsed = _parse_gemini_response(raw_response)
    logger.debug(f"✅ Parsed — root_cause='{parsed['root_cause']}' affected={parsed['affected_services']}")
    trace_id = str(uuid.uuid4())

    # ── Persist reasoning trace ─────────────────────────────────────────────
    logger.debug(f"💾 Persisting reasoning trace id={trace_id} to PostgreSQL...")
    trace = ReasoningTrace(
        id=trace_id,
        question=request.question,
        answer=parsed["answer"],
        reasoning_trace=parsed["reasoning_trace"],
        root_cause=parsed["root_cause"],
        affected_services=parsed["affected_services"],
        sources=[c.model_dump() for c in fused],
    )
    db.add(trace)
    await db.commit()
    logger.info(f"✅ Query complete — trace_id={trace_id}")

    return QueryResponse(
        question=request.question,
        answer=parsed["answer"],
        reasoning_trace=parsed["reasoning_trace"],
        root_cause=parsed["root_cause"],
        affected_services=parsed["affected_services"],
        sources=fused,
        trace_id=trace_id,
    )
