"""
Evaluation module — RAGAS-style metrics implemented with Gemini via LangChain.

Replaces the ragas package entirely to avoid the ragas → langchain_openai →
openai → typing_extensions version conflict chain.

Metrics implemented:
  - Faithfulness      : Is the answer grounded in the retrieved contexts?
  - Answer Relevancy  : Does the answer address the question?
  - Context Precision : Are the contexts relevant to the question?
  - Context Recall    : Do the contexts cover the ground truth?

Each metric is scored 0.0 – 1.0 by asking Gemini to rate the pair.
"""

from __future__ import annotations
import re
import uuid
import logging
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import EvalRequest, EvalResponse
from app.models.db_models import EvaluationResult
from app.reasoning.gemini_client import generate

logger = logging.getLogger("devllm.evaluation")


# ── Prompt helpers ────────────────────────────────────────────────────────────

def _score_prompt(task: str, content: str) -> str:
    return (
        f"{task}\n\n"
        f"{content}\n\n"
        "Respond with ONLY a decimal number between 0.0 and 1.0 representing the score. "
        "No explanation, no units — just the number."
    )


def _parse_score(text: str) -> float:
    """Extract the first float found in the LLM response."""
    m = re.search(r"\d+\.\d+|\d+", text.strip())
    if m:
        val = float(m.group())
        return min(max(val, 0.0), 1.0)
    logger.warning(f"⚠️  Could not parse score from: '{text}' — defaulting to 0.0")
    return 0.0


async def _score_faithfulness(answer: str, contexts: list[str]) -> float:
    """Is every claim in the answer supported by the provided contexts?"""
    ctx_block = "\n---\n".join(contexts[:5])  # cap to top 5 contexts
    prompt = _score_prompt(
        "Score the FAITHFULNESS of the answer given the contexts below.\n"
        "Faithfulness = proportion of answer claims that are supported by the contexts.\n"
        "Score 1.0 if every claim is grounded, 0.0 if none are.",
        f"Contexts:\n{ctx_block}\n\nAnswer:\n{answer}",
    )
    logger.debug("⚙️  Scoring faithfulness...")
    result = await generate(prompt)
    score = _parse_score(result)
    logger.debug(f"✅ faithfulness={score}")
    return score


async def _score_answer_relevancy(question: str, answer: str) -> float:
    """Does the answer directly address the question?"""
    prompt = _score_prompt(
        "Score the ANSWER RELEVANCY — how well does the answer address the question?\n"
        "Score 1.0 if fully relevant and on-topic, 0.0 if completely off-topic.",
        f"Question:\n{question}\n\nAnswer:\n{answer}",
    )
    logger.debug("⚙️  Scoring answer relevancy...")
    result = await generate(prompt)
    score = _parse_score(result)
    logger.debug(f"✅ answer_relevancy={score}")
    return score


async def _score_context_precision(question: str, contexts: list[str]) -> float:
    """What fraction of retrieved contexts are actually relevant to the question?"""
    ctx_block = "\n---\n".join(contexts[:5])
    prompt = _score_prompt(
        "Score CONTEXT PRECISION — what fraction of the provided contexts are relevant to answering the question?\n"
        "Score 1.0 if all contexts are relevant, 0.0 if none are.",
        f"Question:\n{question}\n\nContexts:\n{ctx_block}",
    )
    logger.debug("⚙️  Scoring context precision...")
    result = await generate(prompt)
    score = _parse_score(result)
    logger.debug(f"✅ context_precision={score}")
    return score


async def _score_context_recall(contexts: list[str], ground_truth: str) -> float:
    """Do the retrieved contexts contain the information needed to produce the ground truth?"""
    ctx_block = "\n---\n".join(contexts[:5])
    prompt = _score_prompt(
        "Score CONTEXT RECALL — do the provided contexts contain enough information to produce the ground truth answer?\n"
        "Score 1.0 if all ground truth information is present in contexts, 0.0 if none of it is.",
        f"Ground Truth:\n{ground_truth}\n\nContexts:\n{ctx_block}",
    )
    logger.debug("⚙️  Scoring context recall...")
    result = await generate(prompt)
    score = _parse_score(result)
    logger.debug(f"✅ context_recall={score}")
    return score


# ── Main evaluation function ──────────────────────────────────────────────────

async def run_evaluation(
    request: EvalRequest,
    trace_id: str,
    db: AsyncSession,
) -> EvalResponse:
    """
    Compute all four evaluation metrics in parallel using Gemini,
    then persist results to PostgreSQL.
    """
    logger.info(f"📊 Starting evaluation for trace_id={trace_id} | contexts={len(request.contexts)}")

    # Run all four scores in parallel
    faithfulness, answer_relevancy, context_precision, context_recall = await asyncio.gather(
        _score_faithfulness(request.answer, request.contexts),
        _score_answer_relevancy(request.question, request.answer),
        _score_context_precision(request.question, request.contexts),
        _score_context_recall(request.contexts, request.ground_truth),
    )

    logger.info(
        f"✅ Evaluation scores — "
        f"faithfulness={faithfulness:.2f} "
        f"relevancy={answer_relevancy:.2f} "
        f"precision={context_precision:.2f} "
        f"recall={context_recall:.2f}"
    )

    eval_record = EvaluationResult(
        id=str(uuid.uuid4()),
        trace_id=trace_id,
        question=request.question,
        faithfulness=faithfulness,
        answer_relevancy=answer_relevancy,
        context_precision=context_precision,
        context_recall=context_recall,
    )

    logger.debug(f"💾 Persisting evaluation id={eval_record.id}...")
    db.add(eval_record)
    await db.commit()
    logger.info(f"✅ Evaluation persisted — id={eval_record.id}")

    return EvalResponse(
        faithfulness=faithfulness,
        answer_relevancy=answer_relevancy,
        context_precision=context_precision,
        context_recall=context_recall,
    )
