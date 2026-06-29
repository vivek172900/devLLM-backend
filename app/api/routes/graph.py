from fastapi import APIRouter, HTTPException, status
from app.models.schemas import GraphBuildRequest, GraphBuildResponse
from app.graph.builder import upsert_nodes, upsert_edges

router = APIRouter(prefix="/graph", tags=["Knowledge Graph"])


@router.post("/build", response_model=GraphBuildResponse, status_code=status.HTTP_201_CREATED)
async def build_graph(request: GraphBuildRequest):
    """
    Manually upsert nodes and edges into the Neo4j knowledge graph.

    Use this endpoint to seed service dependency relationships.
    """
    try:
        nodes_created = await upsert_nodes(request.nodes)
        edges_created = await upsert_edges(request.edges)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Graph build failed: {str(exc)}",
        )

    return GraphBuildResponse(nodes_created=nodes_created, edges_created=edges_created)
