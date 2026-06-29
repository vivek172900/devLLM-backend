"""
Phase 4: Knowledge Graph builder for Neo4j.

Upserts service nodes and dependency relationships extracted during ingestion
or submitted via the API.
"""

from __future__ import annotations
from app.core.neo4j_client import get_neo4j_driver
from app.models.schemas import GraphNode, GraphEdge


async def upsert_nodes(nodes: list[GraphNode]) -> int:
    """Create or update nodes in Neo4j. Returns count of affected nodes."""
    driver = get_neo4j_driver()
    count = 0
    async with driver.session() as session:
        for node in nodes:
            await session.run(
                f"""
                MERGE (n:{node.node_type} {{name: $name}})
                ON CREATE SET n.created = timestamp()
                """,
                name=node.name,
            )
            count += 1
    return count


async def upsert_edges(edges: list[GraphEdge]) -> int:
    """Create or update relationships in Neo4j. Returns count of affected edges."""
    driver = get_neo4j_driver()
    count = 0
    async with driver.session() as session:
        for edge in edges:
            # Dynamic relationship type requires string formatting
            # Parameters cannot be used for relationship types in Cypher
            safe_rel = edge.relationship.upper().replace(" ", "_").replace("-", "_")
            await session.run(
                f"""
                MATCH (a {{name: $source}})
                MATCH (b {{name: $target}})
                MERGE (a)-[r:{safe_rel}]->(b)
                ON CREATE SET r.created = timestamp()
                """,
                source=edge.source,
                target=edge.target,
            )
            count += 1
    return count


async def build_graph_from_entities(
    service_name: str, entities: list[str]
) -> None:
    """
    Auto-create Service nodes and basic RELATED_TO edges from extracted entities.
    Called automatically during the ingestion pipeline.
    """
    driver = get_neo4j_driver()
    async with driver.session() as session:
        # Ensure the primary service node exists
        await session.run(
            "MERGE (s:Service {name: $name})",
            name=service_name,
        )
        for entity in entities:
            # Upsert entity as a generic node
            await session.run(
                "MERGE (e:Entity {name: $name})",
                name=entity,
            )
            await session.run(
                """
                MATCH (s:Service {name: $service})
                MATCH (e:Entity  {name: $entity})
                MERGE (s)-[:REFERENCES]->(e)
                """,
                service=service_name,
                entity=entity,
            )
