from fastapi import APIRouter, HTTPException, status
from app.models.schemas import IngestRequest, IngestResponse
from app.ingestion.pipeline import ingest_document
from app.core.config import get_settings

router = APIRouter(prefix="/ingest", tags=["Ingestion"])
settings = get_settings()


@router.post("/document", response_model=IngestResponse, status_code=status.HTTP_201_CREATED)
async def ingest_document_endpoint(request: IngestRequest):
    """
    Ingest a single document into the vector store.
    The pipeline chunks, embeds, and stores the document in Qdrant.
    """
    try:
        chunks_stored = await ingest_document(
            content=request.content,
            document_type=request.document_type,
            service_name=request.service_name,
            source_document=request.source_document,
            incident_id=request.incident_id,
            version=request.version,
            extra_metadata=request.extra_metadata,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: {str(exc)}",
        )

    return IngestResponse(
        chunks_stored=chunks_stored,
        collection=settings.QDRANT_COLLECTION,
        message=f"Successfully stored {chunks_stored} chunks.",
    )
