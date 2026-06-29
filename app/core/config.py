from pydantic_settings import BaseSettings
from functools import lru_cache
import os

# Absolute path to .env — always relative to the project root
_ENV_FILE = os.path.normpath(
    os.path.join(os.path.dirname(__file__), "..", "..", ".env")
)


class Settings(BaseSettings):
    APP_NAME: str = "DevLLM"
    DEBUG: bool = False

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str = ""
    QDRANT_COLLECTION: str = "devllm_chunks"

    DATABASE_URL: str = "postgresql://postgres:postgres@127.0.0.1:5432/devllm"

    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "password"

    OPENSEARCH_URL: str = "http://localhost:9200"
    OPENSEARCH_USER: str = "admin"
    OPENSEARCH_PASSWORD: str = "admin"
    OPENSEARCH_INDEX: str = "devllm_logs"

    EMBEDDING_MODEL: str = "models/gemini-embedding-001"
    EMBEDDING_DIM: int = 3072

    TOP_K_CHUNKS: int = 10
    LOG_TOP_K: int = 5

    class Config:
        env_file = _ENV_FILE
        env_file_encoding = "utf-8"
        extra = "ignore"
        # .env file takes priority over system environment variables
        env_file_override = True


@lru_cache()
def get_settings() -> Settings:
    import logging
    s = Settings()
    logging.getLogger("devllm.config").info(
        f"⚙️  Settings loaded — key={s.GEMINI_API_KEY[:16]}... model={s.GEMINI_MODEL}"
    )
    return s
