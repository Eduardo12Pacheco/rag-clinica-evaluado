"""Tests for the frozen domain models."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from clinic_rag.domain.models import (
    Answer,
    AnswerStatus,
    ChunkDraft,
    Citation,
    Classification,
    DocumentSummary,
    EmbeddingProfile,
    GroundednessSummary,
    GuardAction,
    GuardOutcome,
    IngestReport,
    JudgeKind,
    ParsedDocument,
    RetrievalFilters,
    RetrievalMode,
    RetrievedChunk,
    Role,
    RunOptions,
    ScoreBreakdown,
    TokenUsage,
)


def make_chunk(**overrides: object) -> RetrievedChunk:
    data: dict[str, object] = {
        "chunk_id": "limpieza:v1:0001:abcd1234",
        "doc_id": "servicios-y-precios",
        "doc_title": "Servicios y precios",
        "version": 1,
        "ordinal": 1,
        "heading_path": ("Servicios",),
        "text": "Limpieza dental (profilaxis): 45 minutos, $40.00.",
        "index_text": (
            "Servicios y precios > Servicios\nLimpieza dental (profilaxis): 45 minutos, $40.00."
        ),
        "start": 10,
        "end": 58,
        "page": None,
        "classification": Classification.PUBLIC,
        "risk_flags": [],
        "scores": ScoreBreakdown(bm25_rank=1, bm25_score=1.5, rrf=0.5),
        "rank": 1,
        "source_query": "cuánto cuesta la limpieza",
    }
    data.update(overrides)
    return RetrievedChunk.model_validate(data)


def test_enum_values_match_the_contract() -> None:
    assert [r.value for r in Role] == ["patient", "operator"]
    assert [c.value for c in Classification] == ["public", "internal"]
    assert [s.value for s in AnswerStatus] == [
        "answered",
        "abstained",
        "out_of_domain",
        "blocked_medical",
        "blocked_emergency",
        "blocked_injection",
        "error",
    ]
    assert [a.value for a in GuardAction] == ["pass", "injection", "emergency", "medical"]
    assert [m.value for m in RetrievalMode] == ["bm25", "vector", "hybrid"]
    assert [j.value for j in JudgeKind] == ["off", "deterministic", "llm"]


def test_models_are_frozen_and_forbid_extra_fields() -> None:
    chunk = make_chunk()
    with pytest.raises(ValidationError):
        chunk.rank = 2  # type: ignore[misc]
    with pytest.raises(ValidationError):
        RetrievedChunk.model_validate({**chunk.model_dump(), "unknown": True})


def test_answer_to_public_dict_is_json_serializable() -> None:
    answer = Answer(
        run_id="run_1",
        question="¿Cuánto cuesta la limpieza?",
        role=Role.PATIENT,
        status=AnswerStatus.ANSWERED,
        text="Cuesta $40.00 [1].",
        citations=[
            Citation(
                n=1,
                chunk_id="c1",
                doc_id="servicios-y-precios",
                doc_title="Servicios y precios",
                heading_path=("Servicios",),
                quote="Limpieza dental (profilaxis): 45 minutos, $40.00.",
            )
        ],
        retrieved=[make_chunk()],
        guard=GuardOutcome(action=GuardAction.PASS),
        groundedness=GroundednessSummary(
            supported=1, total=1, citation_accuracy=1.0, judge="deterministic", sentences=[]
        ),
        usage=TokenUsage(prompt=10, completion=5),
        model={"chat": "fake", "embeddings": "fake", "reranker": "none"},
    )
    payload = answer.to_public_dict()
    assert payload["status"] == "answered"
    assert payload["role"] == "patient"
    assert payload["guard"]["action"] == "pass"
    assert payload["retrieved"][0]["scores"]["bm25_rank"] == 1
    assert json.loads(json.dumps(payload))["citations"][0]["n"] == 1
    assert answer.usage.total == 15


def test_cited_quote_short_text_is_returned_stripped() -> None:
    chunk = make_chunk(text="  Texto corto.  ")
    assert chunk.cited_quote() == "Texto corto."


def test_cited_quote_truncates_at_a_word_boundary() -> None:
    chunk = make_chunk(text=" ".join(["palabra"] * 80))
    quote = chunk.cited_quote(max_chars=20)
    assert len(quote) <= 21
    assert quote.endswith("…")
    assert "palabra" in quote
    assert not quote.startswith(" ")


def test_cited_quote_handles_a_giant_unbreakable_token() -> None:
    chunk = make_chunk(text="x" * 300)
    quote = chunk.cited_quote(max_chars=10)
    assert quote == "xxxxxxxxxx…"


def test_run_options_defaults() -> None:
    options = RunOptions()
    assert options.k == 5
    assert options.mode is RetrievalMode.HYBRID
    assert options.rerank is None
    assert options.judge is JudgeKind.DETERMINISTIC
    assert options.context_k == 5
    assert options.include_flagged is False


def test_filters_are_frozen_sets() -> None:
    filters = RetrievalFilters(
        doc_ids=frozenset({"a"}), classifications=frozenset({Classification.PUBLIC})
    )
    assert filters.doc_ids == frozenset({"a"})
    assert filters.source_types is None


def test_embedding_profile_id_contains_provider_model_and_dim() -> None:
    profile = EmbeddingProfile(provider="fake", model="hash", dim=256)
    assert profile.id == "fake-hash-256"


def test_parsed_document_and_chunk_draft() -> None:
    document = ParsedDocument(
        title="Título",
        text="# Título\n\nCuerpo.",
        headings=[{"level": 1, "text": "Título", "start": 0, "end": 8}],
        pages=[],
        metadata={},
        source_type="markdown",
    )
    assert document.doc_id is None
    assert document.headings[0].text == "Título"
    draft = ChunkDraft(start=0, end=8, text="# Título", heading_path=("Título",), page=None)
    assert draft.heading_path == ("Título",)


def test_ingest_report_defaults_are_zero() -> None:
    report = IngestReport()
    assert (report.added, report.updated, report.unchanged) == (0, 0, 0)
    assert report.warnings == []


def test_document_summary_fields() -> None:
    summary = DocumentSummary(
        id="horarios-y-sedes",
        title="Horarios y sedes",
        classification=Classification.PUBLIC,
        status="active",
        source_type="markdown",
        version=1,
        n_chunks=3,
        content_hash="abc",
        updated_at="2026-11-22T00:00:00Z",
    )
    assert summary.classification is Classification.PUBLIC
