"""
Document-aware chunking strategy.

Each document type uses a different splitting heuristic so that
chunk boundaries respect the natural structure of the content.
"""

from __future__ import annotations
import re
import uuid
from dataclasses import dataclass, field
from app.models.schemas import DocumentType


@dataclass
class Chunk:
    chunk_id: str
    text: str
    document_type: str
    service_name: str
    source_document: str
    incident_id: str | None = None
    version: str | None = None
    entities: list[str] = field(default_factory=list)
    extra_metadata: dict = field(default_factory=dict)


# Target token window per chunk (rough word proxy: 1 token ≈ 0.75 words)
_MIN_WORDS = 375   # ~500 tokens
_MAX_WORDS = 600   # ~800 tokens
_OVERLAP_WORDS = 112  # ~150 tokens


def _split_by_words(text: str, max_words: int, overlap: int) -> list[str]:
    """Generic sliding-window word splitter."""
    words = text.split()
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + max_words, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start += max_words - overlap
    return chunks


def _split_architecture(text: str) -> list[str]:
    """Split by top-level service sections (## Service or --- delimiters)."""
    sections = re.split(r"\n(?=#{1,3} |\Z)", text)
    result: list[str] = []
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        if len(sec.split()) > _MAX_WORDS:
            result.extend(_split_by_words(sec, _MAX_WORDS, _OVERLAP_WORDS))
        else:
            result.append(sec)
    return result or _split_by_words(text, _MAX_WORDS, _OVERLAP_WORDS)


def _split_api_doc(text: str) -> list[str]:
    """Split by HTTP endpoint blocks (GET /path, POST /path …)."""
    sections = re.split(r"\n(?=(?:GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS) \/)", text)
    result: list[str] = []
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        if len(sec.split()) > _MAX_WORDS:
            result.extend(_split_by_words(sec, _MAX_WORDS, _OVERLAP_WORDS))
        else:
            result.append(sec)
    return result or _split_by_words(text, _MAX_WORDS, _OVERLAP_WORDS)


def _split_runbook(text: str) -> list[str]:
    """Split by numbered procedure steps."""
    sections = re.split(r"\n(?=\d+\. )", text)
    result: list[str] = []
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        if len(sec.split()) > _MAX_WORDS:
            result.extend(_split_by_words(sec, _MAX_WORDS, _OVERLAP_WORDS))
        else:
            result.append(sec)
    return result or _split_by_words(text, _MAX_WORDS, _OVERLAP_WORDS)


_CHUNK_STRATEGIES = {
    DocumentType.ARCHITECTURE: _split_architecture,
    DocumentType.API_DOC: _split_api_doc,
    DocumentType.RUNBOOK: _split_runbook,
}


def chunk_document(
    content: str,
    document_type: DocumentType,
    service_name: str,
    source_document: str,
    incident_id: str | None = None,
    version: str | None = None,
    extra_metadata: dict | None = None,
) -> list[Chunk]:
    """
    Chunk a document according to its type and return Chunk objects
    ready for embedding and storage.
    """
    splitter = _CHUNK_STRATEGIES.get(document_type, lambda t: _split_by_words(t, _MAX_WORDS, _OVERLAP_WORDS))
    raw_chunks = splitter(content)

    chunks: list[Chunk] = []
    for raw in raw_chunks:
        raw = raw.strip()
        if len(raw.split()) < 20:  # skip noise fragments
            continue
        chunks.append(
            Chunk(
                chunk_id=str(uuid.uuid4()),
                text=raw,
                document_type=document_type.value,
                service_name=service_name,
                source_document=source_document,
                incident_id=incident_id,
                version=version,
                extra_metadata=extra_metadata or {},
            )
        )
    return chunks
