from fastapi import APIRouter, HTTPException, status
from app.models.schemas import LogEntry, LogIngestResponse
from app.core.opensearch_client import get_opensearch_client
from app.core.config import get_settings

router = APIRouter(prefix="/logs", tags=["Logs"])
settings = get_settings()


@router.post("/ingest", response_model=LogIngestResponse, status_code=status.HTTP_201_CREATED)
async def ingest_logs(entries: list[LogEntry]):
    """
    Bulk ingest log entries into OpenSearch.
    Logs are stored as-is and retrieved via BM25 at query time.
    """
    if not entries:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No log entries provided.")

    client = get_opensearch_client()

    # Build OpenSearch bulk body
    bulk_body = []
    for entry in entries:
        bulk_body.append({"index": {"_index": settings.OPENSEARCH_INDEX}})
        bulk_body.append(entry.model_dump(mode="json"))

    try:
        response = await client.bulk(body=bulk_body)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Log ingestion failed: {str(exc)}",
        )

    errors = [item for item in response.get("items", []) if "error" in item.get("index", {})]
    indexed = len(entries) - len(errors)

    return LogIngestResponse(indexed=indexed, index=settings.OPENSEARCH_INDEX)
