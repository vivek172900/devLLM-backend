"""Neo4j async driver singleton."""

from __future__ import annotations
import logging
from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger("devllm.core.neo4j")

_driver = None


def get_neo4j_driver():
    global _driver
    if _driver is None:
        logger.debug(f"📦 Creating Neo4j driver — uri={settings.NEO4J_URI}")
        try:
            from neo4j import AsyncGraphDatabase  # type: ignore
            _driver = AsyncGraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
            )
            logger.info("✅ Neo4j driver ready")
        except Exception as exc:
            logger.warning(f"⚠️  Neo4j driver init failed: {exc}. Graph features will be unavailable.")
            raise
    return _driver


async def close_neo4j_driver() -> None:
    global _driver
    if _driver is not None:
        logger.debug("🛑 Closing Neo4j driver...")
        try:
            await _driver.close()
        except Exception as exc:
            logger.warning(f"Neo4j close error (ignored): {exc}")
        finally:
            _driver = None
        logger.info("✅ Neo4j driver closed")
