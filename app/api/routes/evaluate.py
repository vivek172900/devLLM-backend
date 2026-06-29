from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import EvalRequest, EvalResponse
from app.evaluation.ragas_eval import run_evaluation
from app.core.database import get_db

router = APIRouter(prefix="/evaluate", tags=["Evaluation"])


@router.post("/", response_model=EvalResponse)
async def evaluate_endpoint(
    request: EvalRequest,
    trace_id: str = Query(..., description="The trace_id from the /query response to attach scores to"),
    db: AsyncSession = Depends(get_db),
):
    """
    Run RAGAS evaluation on a query-answer pair.
    Provide the `trace_id` from a prior /query response to link scores to a trace.
    """
    try:
        return await run_evaluation(request, trace_id, db)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Evaluation failed: {str(exc)}",
        )
