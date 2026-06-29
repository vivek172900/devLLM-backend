"""Shared Pydantic schemas used across the API."""

from __future__ import annotations
from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


# ─── Document Types ──────────────────────────────────────────────────────────

class DocumentType(str, Enum):
    ARCHITECTURE = "architecture"
    API_DOC = "api_doc"
    RUNBOOK = "runbook"
    JIRA = "jira"
    POSTMORTEM = "postmortem"
    DEPLOYMENT = "deployment"
    DEPENDENCY = "dependency"


# ─── Ingestion ───────────────────────────────────────────────────────────────

class IngestRequest(BaseModel):
    content: str = Field(..., description="Raw document text to ingest")
    document_type: DocumentType
    service_name: str
    source_document: str
    incident_id: str | None = None
    version: str | None = None
    extra_metadata: dict[str, Any] = Field(default_factory=dict)


class IngestResponse(BaseModel):
    chunks_stored: int
    collection: str
    message: str


# ─── Log Ingestion ────────────────────────────────────────────────────────────

class LogEntry(BaseModel):
    timestamp: datetime
    service_name: str
    level: str
    message: str
    trace_id: str | None = None
    incident_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class LogIngestResponse(BaseModel):
    indexed: int
    index: str


# ─── Query / RAG ─────────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str = Field(..., min_length=5)
    service_filter: str | None = None
    document_types: list[DocumentType] | None = None
    top_k: int = Field(default=10, ge=1, le=20)


class SourceChunk(BaseModel):
    chunk_id: str
    text: str
    document_type: str
    service_name: str
    source_document: str
    score: float
    retriever: str  # "vector" | "graph" | "log"


class QueryResponse(BaseModel):
    question: str
    answer: str
    reasoning_trace: str
    sources: list[SourceChunk]
    root_cause: str | None = None
    affected_services: list[str]
    trace_id: str


# ─── Knowledge Graph ─────────────────────────────────────────────────────────

class GraphNode(BaseModel):
    name: str
    node_type: str  # Service | Database | Cache | Incident


class GraphEdge(BaseModel):
    source: str
    target: str
    relationship: str  # calls | depends_on | uses | affects


class GraphBuildRequest(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class GraphBuildResponse(BaseModel):
    nodes_created: int
    edges_created: int


# ─── Evaluation ──────────────────────────────────────────────────────────────

class EvalRequest(BaseModel):
    question: str
    answer: str
    contexts: list[str]
    ground_truth: str


class EvalResponse(BaseModel):
    faithfulness: float
    answer_relevancy: float
    context_precision: float
    context_recall: float
