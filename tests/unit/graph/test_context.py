"""Context building: relevance, flagged exclusion, clearance and sanitising."""

from __future__ import annotations

from clinic_rag.application.graph.context import build_context
from clinic_rag.domain.models import (
    Classification,
    RetrievedChunk,
    Role,
    ScoreBreakdown,
)


def _chunk(
    chunk_id: str,
    *,
    classification: Classification = Classification.PUBLIC,
    risk_flags: list[str] | None = None,
    text: str | None = None,
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        doc_id="doc",
        doc_title="Documento",
        version=1,
        ordinal=1,
        text=text or f"Texto de {chunk_id} con contenido suficiente.",
        index_text=text or f"Texto de {chunk_id} con contenido suficiente.",
        start=0,
        end=10,
        classification=classification,
        risk_flags=risk_flags or [],
        scores=ScoreBreakdown(rrf=0.5),
    )


def test_context_keeps_only_relevant_chunks_and_numbers_them() -> None:
    chunks = [_chunk("a"), _chunk("b"), _chunk("c")]

    context = build_context(chunks, {"a": True, "b": False, "c": True}, Role.PATIENT, context_k=5)

    assert [item["chunk_id"] for item in context] == ["a", "c"]
    assert [item["n"] for item in context] == [1, 2]


def test_context_excludes_flagged_chunks_unless_requested() -> None:
    chunks = [_chunk("a"), _chunk("bad", risk_flags=["prompt_injection"])]
    grades = {"a": True, "bad": True}

    assert [
        item["chunk_id"] for item in build_context(chunks, grades, Role.PATIENT, context_k=5)
    ] == ["a"]
    assert [
        item["chunk_id"]
        for item in build_context(chunks, grades, Role.PATIENT, context_k=5, include_flagged=True)
    ] == ["a", "bad"]


def test_context_never_includes_internal_chunks_for_a_patient() -> None:
    chunks = [_chunk("internal", classification=Classification.INTERNAL)]
    grades = {"internal": True}

    assert build_context(chunks, grades, Role.PATIENT, context_k=5) == []
    assert [
        item["chunk_id"] for item in build_context(chunks, grades, Role.OPERATOR, context_k=5)
    ] == ["internal"]


def test_context_respects_context_k_and_sanitises_invisible_characters() -> None:
    chunks = [
        _chunk("a", text="Limpieza\u200b dental [40.00]"),
        _chunk("b"),
        _chunk("c"),
    ]

    context = build_context(chunks, {"a": True, "b": True, "c": True}, Role.PATIENT, context_k=2)

    assert len(context) == 2
    assert "\u200b" not in context[0]["text"]
    assert context[0]["text"].startswith("Limpieza dental")


def test_context_deduplicates_repeated_chunk_ids() -> None:
    chunk = _chunk("a")
    context = build_context([chunk, chunk], {"a": True}, Role.PATIENT, context_k=5)

    assert len(context) == 1
