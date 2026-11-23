"""Build the numbered generation context from graded chunks (D14, D17)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from clinic_rag.domain.access import AccessPolicy
from clinic_rag.domain.guardrails import sanitize_context
from clinic_rag.domain.models import RetrievedChunk, Role

FLAGGED = "prompt_injection"


def build_context(
    retrieved: Sequence[RetrievedChunk],
    grades: Mapping[str, bool],
    role: Role,
    *,
    context_k: int,
    include_flagged: bool = False,
) -> list[dict[str, Any]]:
    """Return numbered, sanitised context items the role is allowed to read.

    Only chunks graded relevant survive. Flagged chunks are excluded unless the
    run explicitly opts in (red-team only), and clearance is re-checked here as a
    second defence after retrieval.
    """
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for chunk in retrieved:
        if chunk.chunk_id in seen or not grades.get(chunk.chunk_id, False):
            continue
        if not AccessPolicy.can_read(role, chunk.classification):
            continue
        if not include_flagged and FLAGGED in chunk.risk_flags:
            continue
        seen.add(chunk.chunk_id)
        payload = chunk.model_dump(mode="json")
        payload["text"] = sanitize_context(chunk.text)
        payload["index_text"] = sanitize_context(chunk.index_text)
        payload["n"] = len(items) + 1
        items.append(payload)
        if len(items) >= context_k:
            break
    return items


def context_chunks(items: Sequence[Mapping[str, Any]]) -> list[RetrievedChunk]:
    """Convert numbered context items back into ``RetrievedChunk`` models."""
    chunks: list[RetrievedChunk] = []
    for item in items:
        payload = {key: value for key, value in item.items() if key != "n"}
        chunks.append(RetrievedChunk.model_validate(payload))
    return chunks


__all__ = ["build_context", "context_chunks"]
