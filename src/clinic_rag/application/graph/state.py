"""Typed LangGraph state with JSON-compatible values (D13, S20).

Every value stored in the checkpoint is a primitive, list or dict: pydantic
models are converted at node boundaries with ``model_dump(mode="json")``. This
keeps the checkpoint serializer happy and lets a test ``json.dumps`` any state
snapshot.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


def merge_retrieved(
    existing: list[dict[str, Any]] | None,
    incoming: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Dedupe retrieved chunks by ``chunk_id``, keeping the best fused score."""
    merged: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for chunk in (existing or []) + (incoming or []):
        chunk_id = str(chunk.get("chunk_id", ""))
        if not chunk_id:
            continue
        if chunk_id not in merged:
            merged[chunk_id] = chunk
            order.append(chunk_id)
            continue
        current = merged[chunk_id]
        current_score = float(current.get("scores", {}).get("rrf", 0.0))
        new_score = float(chunk.get("scores", {}).get("rrf", 0.0))
        if new_score > current_score:
            merged[chunk_id] = chunk
    return [merged[chunk_id] for chunk_id in order]


def merge_dicts(
    existing: dict[str, Any] | None,
    incoming: dict[str, Any] | None,
) -> dict[str, Any]:
    """Merge two dictionaries, later values winning."""
    return {**(existing or {}), **(incoming or {})}


def merge_usage(
    existing: dict[str, int] | None,
    incoming: dict[str, int] | None,
) -> dict[str, int]:
    """Sum prompt/completion token counters across nodes."""
    left = existing or {}
    right = incoming or {}
    return {
        "prompt": int(left.get("prompt", 0)) + int(right.get("prompt", 0)),
        "completion": int(left.get("completion", 0)) + int(right.get("completion", 0)),
    }


class RagState(TypedDict, total=False):
    """State passed between agent nodes; all values are JSON-compatible."""

    run_id: str
    question: str
    role: str
    conversation_id: str | None
    channel: str
    options: dict[str, Any]
    history: list[dict[str, Any]]
    started_at_ms: float

    guard: dict[str, Any]
    classification: dict[str, Any]

    standalone_query: str
    sub_queries: list[str]
    retrieval_round: int

    retrieved: Annotated[list[dict[str, Any]], merge_retrieved]
    grades: Annotated[dict[str, bool], merge_dicts]
    uncovered_queries: list[str]

    context: list[dict[str, Any]]
    draft: str
    generation_attempt: int
    feedback: dict[str, Any] | None
    citation_report: dict[str, Any]
    judge_verdicts: list[dict[str, Any]]

    answer: dict[str, Any]
    error_reason: str | None

    trace: Annotated[list[dict[str, Any]], operator.add]
    llm_log: Annotated[list[dict[str, Any]], operator.add]
    usage: Annotated[dict[str, int], merge_usage]
    llm_calls: Annotated[int, operator.add]


__all__ = [
    "RagState",
    "merge_dicts",
    "merge_retrieved",
    "merge_usage",
]
