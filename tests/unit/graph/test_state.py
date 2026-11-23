"""Graph state reducers and JSON compatibility (D13, S20)."""

from __future__ import annotations

import json

from clinic_rag.application.graph.state import (
    RagState,
    merge_dicts,
    merge_retrieved,
    merge_usage,
)


def _chunk(chunk_id: str, rrf: float) -> dict[str, object]:
    return {"chunk_id": chunk_id, "scores": {"rrf": rrf}, "text": chunk_id}


def test_merge_retrieved_dedupes_keeping_the_best_fused_score() -> None:
    existing = [_chunk("a", 0.1), _chunk("b", 0.2)]
    incoming = [_chunk("b", 0.3), _chunk("c", 0.05)]

    merged = merge_retrieved(existing, incoming)

    assert [item["chunk_id"] for item in merged] == ["a", "b", "c"]
    assert merged[1]["scores"] == {"rrf": 0.3}


def test_merge_retrieved_keeps_existing_when_incoming_score_is_lower() -> None:
    merged = merge_retrieved([_chunk("a", 0.5)], [_chunk("a", 0.1)])

    assert merged == [_chunk("a", 0.5)]


def test_merge_retrieved_accepts_missing_reducer_inputs() -> None:
    assert merge_retrieved(None, [_chunk("a", 0.1)]) == [_chunk("a", 0.1)]
    assert merge_retrieved([_chunk("a", 0.1)], None) == [_chunk("a", 0.1)]


def test_merge_dicts_and_usage_are_additive() -> None:
    assert merge_dicts({"a": True}, {"b": False}) == {"a": True, "b": False}
    assert merge_usage({"prompt": 2, "completion": 3}, {"prompt": 1, "completion": 4}) == {
        "prompt": 3,
        "completion": 7,
    }
    assert merge_usage(None, {"prompt": 1, "completion": 1}) == {"prompt": 1, "completion": 1}


def test_rag_state_snapshot_is_json_compatible() -> None:
    snapshot: RagState = {
        "run_id": "run_test",
        "question": "¿Cuánto cuesta la limpieza?",
        "role": "patient",
        "options": {"k": 5, "mode": "hybrid", "judge": "deterministic"},
        "retrieved": [_chunk("a", 0.1)],
        "grades": {"a": True},
        "trace": [{"node": "intake", "start_ms": 0.0, "duration_ms": 1.0, "summary": {}}],
        "usage": {"prompt": 1, "completion": 1},
        "llm_calls": 1,
    }

    encoded = json.dumps(snapshot, ensure_ascii=False)

    assert "intake" in encoded
