from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.schemas import QueryRequest, QueryResponse
from app.reasoning.engine import run_query
from app.core.database import get_db

router = APIRouter(prefix="/query", tags=["Query"])


@router.post("/", response_model=QueryResponse)
async def query_endpoint(request: QueryRequest, db: AsyncSession = Depends(get_db)):
    """
    Main DevLLM query endpoint.

    Runs the full production flow:
    Vector retrieval -> Graph retrieval -> Log retrieval -> Context fusion -> Gemini reasoning
    """
    try:
        return await run_query(request, db)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query failed: {str(exc)}",
        )
