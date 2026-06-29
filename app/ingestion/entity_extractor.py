"""
Lightweight entity extractor using regex + keyword heuristics.
Runs during ingestion so graph nodes are ready for Phase 4.

For production you can swap this with a spaCy NER model or
a Gemini extraction call without changing the interface.
"""

from __future__ import annotations
import re

# Patterns that look like service / component names
_SERVICE_PATTERNS = [
    r"\b([A-Z][a-z]+(?:Service|API|Worker|Job|DB|Cache|Queue|Gateway|Proxy))\b",
    r"\b(payment|auth|order|inventory|notification|search|analytics|shipping|user)[_-]?service\b",
]

# Incident IDs like INC-1234, JIRA-567
_INCIDENT_PATTERN = r"\b([A-Z]{2,6}-\d{2,6})\b"

# Version tags like v1.2.3 or 2.0
_VERSION_PATTERN = r"\bv?\d+\.\d+(?:\.\d+)?\b"


def extract_entities(text: str) -> list[str]:
    """Return a deduplicated list of entity strings found in text."""
    entities: set[str] = set()

    for pattern in _SERVICE_PATTERNS:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            entities.add(m.group(1).lower())

    for m in re.finditer(_INCIDENT_PATTERN, text):
        entities.add(m.group(1))

    for m in re.finditer(_VERSION_PATTERN, text):
        entities.add(m.group(0))

    return sorted(entities)
