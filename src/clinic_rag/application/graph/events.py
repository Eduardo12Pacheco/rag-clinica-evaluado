"""Map LangGraph stream output to typed ``RagEvent`` objects (D13, S30)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from clinic_rag.domain.models import RagEvent


def run_started(run_id: str, role: str) -> RagEvent:
    """Event emitted before the graph executes."""
    return RagEvent(type="run_started", data={"run_id": run_id, "role": role})


def done(run_id: str, duration_ms: float) -> RagEvent:
    """Event emitted after the final answer."""
    return RagEvent(type="done", data={"run_id": run_id, "duration_ms": round(duration_ms, 3)})


def events_from_update(node: str, update: dict[str, Any]) -> list[RagEvent]:
    """Translate one ``updates`` payload into zero or more typed events."""
    events: list[RagEvent] = []
    for trace in update.get("trace") or []:
        events.append(RagEvent(type="node_finished", data=trace))
    if "guard" in update:
        events.append(RagEvent(type="guard", data=dict(update["guard"])))
    retrieved = update.get("retrieved")
    if retrieved:
        events.append(
            RagEvent(
                type="retrieval",
                data={
                    "node": node,
                    "items": [
                        {
                            "chunk_id": item.get("chunk_id"),
                            "doc_id": item.get("doc_id"),
                            "doc_title": item.get("doc_title"),
                            "classification": item.get("classification"),
                            "rank": item.get("rank"),
                            "source_query": item.get("source_query"),
                        }
                        for item in retrieved
                    ],
                },
            )
        )
    if update.get("grades"):
        events.append(
            RagEvent(
                type="grades",
                data={
                    "items": [
                        {"chunk_id": chunk_id, "relevant": relevant}
                        for chunk_id, relevant in update["grades"].items()
                    ]
                },
            )
        )
    if "context" in update:
        events.append(
            RagEvent(
                type="context",
                data={
                    "items": [
                        {
                            "n": item.get("n"),
                            "chunk_id": item.get("chunk_id"),
                            "doc_title": item.get("doc_title"),
                            "heading_path": item.get("heading_path"),
                        }
                        for item in update["context"]
                    ]
                },
            )
        )
    if "answer" in update:
        events.append(RagEvent(type="answer", data=dict(update["answer"])))
    return events


def iter_events(graph: Any, inputs: dict[str, Any], config: dict[str, Any]) -> Iterator[RagEvent]:
    """Yield typed events from ``graph.stream(stream_mode=["updates","custom"])``."""
    for mode, payload in graph.stream(inputs, config, stream_mode=["updates", "custom"]):
        if mode == "custom":
            if isinstance(payload, dict):
                yield RagEvent(type=str(payload.get("type", "custom")), data=dict(payload))
            continue
        if not isinstance(payload, dict):
            continue
        for node, update in payload.items():
            if isinstance(update, dict):
                yield from events_from_update(str(node), update)


__all__ = ["done", "events_from_update", "iter_events", "run_started"]
