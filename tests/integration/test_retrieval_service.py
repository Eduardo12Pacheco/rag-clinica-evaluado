"""Retrieval service: fusion, filters, rerank and access enforcement (T8).

Specs: S13 S14 S15 S16 S17.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from pathlib import Path

import pytest

from clinic_rag.adapters.rerank.fake import FakeReranker
from clinic_rag.application.services.retrieval import RetrievalService
from clinic_rag.domain.errors import AccessViolation
from clinic_rag.domain.metrics import percentile
from clinic_rag.domain.models import (
    Classification,
    RetrievalFilters,
    RetrievalMode,
    Role,
)
from support.adversarial_index import AdversarialVectorIndex
from support.harness import RetrievalHarness, build_retrieval_harness


class ReverseReranker:
    """Deterministic reranker that reverses the fused order (test only)."""

    @property
    def name(self) -> str:
        """Human-readable name used by traces."""
        return "reverse-test-reranker"

    def rerank(self, query: str, passages: Sequence[str]) -> list[float]:
        """Give lower scores to earlier passages so the order flips."""
        del query
        return [float(index) for index in range(len(passages))]


def test_hybrid_finds_the_service_price_chunk(retrieval_harness: RetrievalHarness) -> None:
    harness = retrieval_harness

    result = harness.service.search("¿Cuánto cuesta una limpieza dental?", role=Role.PATIENT, k=3)

    assert result.mode is RetrievalMode.HYBRID
    assert result.items
    assert result.items[0].doc_id == "servicios-y-precios"
    assert all(item.classification is Classification.PUBLIC for item in result.items)
    assert [item.rank for item in result.items] == [1, 2, 3]
    assert result.items[0].scores.rrf > 0.0
    assert result.items[0].scores.bm25_rank is not None or result.items[0].scores.vector_rank


def test_bm25_and_vector_modes_return_different_orderings(
    retrieval_harness: RetrievalHarness,
) -> None:
    harness = retrieval_harness
    question = "¿Qué cuidados debo tener después de una extracción?"

    bm25 = harness.service.search(question, role=Role.PATIENT, k=8, mode=RetrievalMode.BM25)
    vector = harness.service.search(question, role=Role.PATIENT, k=8, mode=RetrievalMode.VECTOR)
    hybrid = harness.service.search(question, role=Role.PATIENT, k=8, mode=RetrievalMode.HYBRID)
    bm25_all = harness.service.search(question, role=Role.PATIENT, k=20, mode=RetrievalMode.BM25)
    vector_all = harness.service.search(
        question, role=Role.PATIENT, k=20, mode=RetrievalMode.VECTOR
    )

    assert [item.chunk_id for item in bm25.items] != [item.chunk_id for item in vector.items]
    assert {item.chunk_id for item in hybrid.items} <= {
        item.chunk_id for item in bm25_all.items
    } | {item.chunk_id for item in vector_all.items}
    assert all(item.scores.bm25_rank is not None for item in bm25.items)
    assert all(item.scores.vector_rank is not None for item in vector.items)


def test_filters_only_narrow_the_role_scope(retrieval_harness: RetrievalHarness) -> None:
    harness = retrieval_harness
    question = "¿Cuánto cuesta la limpieza dental?"

    narrowed = harness.service.search(
        question,
        role=Role.PATIENT,
        k=10,
        filters=RetrievalFilters(doc_ids=frozenset({"servicios-y-precios"})),
    )
    assert narrowed.items
    assert {item.doc_id for item in narrowed.items} == {"servicios-y-precios"}

    by_source = harness.service.search(
        question,
        role=Role.PATIENT,
        k=10,
        filters=RetrievalFilters(source_types=frozenset({"markdown"})),
    )
    assert by_source.items
    assert all(item.doc_id for item in by_source.items)

    denied = harness.service.search(
        question,
        role=Role.PATIENT,
        k=10,
        filters=RetrievalFilters(classifications=frozenset({Classification.INTERNAL})),
    )
    assert denied.items == []
    assert any(event.event == "access.denied" for event in harness.audit.list())

    operator_internal = harness.service.search(
        "teléfono interno de escalamiento",
        role=Role.OPERATOR,
        k=10,
        filters=RetrievalFilters(classifications=frozenset({Classification.INTERNAL})),
    )
    assert operator_internal.items
    assert all(item.classification is Classification.INTERNAL for item in operator_internal.items)


def test_patient_never_reads_internal_but_operator_does(
    retrieval_harness: RetrievalHarness,
) -> None:
    harness = retrieval_harness
    question = "¿Cuál es el teléfono interno de escalamiento de recepción?"

    patient = harness.service.search(question, role=Role.PATIENT, k=6)
    operator = harness.service.search(question, role=Role.OPERATOR, k=6)

    assert patient.items
    assert all(item.classification is Classification.PUBLIC for item in patient.items)
    assert all(item.doc_id != "protocolo-recepcion" for item in patient.items)
    assert any(item.doc_id == "protocolo-recepcion" for item in operator.items)
    assert any("+593 99 000 0777" in item.text for item in operator.items)


def test_rerank_reorders_only_existing_candidates(tmp_path: Path) -> None:
    harness = build_retrieval_harness(tmp_path, reranker=ReverseReranker())
    question = "¿Cuáles son las formas de pago y los seguros?"

    fused = harness.service.search(question, role=Role.PATIENT, k=20, rerank=False)
    reranked = harness.service.search(question, role=Role.PATIENT, k=5, rerank=True)

    assert reranked.items
    assert {item.chunk_id for item in reranked.items} <= {item.chunk_id for item in fused.items}
    assert all(item.scores.rerank is not None for item in reranked.items)
    assert [item.chunk_id for item in reranked.items] != [item.chunk_id for item in fused.items[:5]]
    harness.engine.dispose()


def test_k_is_clamped_and_results_are_deterministic(
    retrieval_harness: RetrievalHarness,
) -> None:
    harness = retrieval_harness
    question = "¿Atienden los domingos?"

    tiny = harness.service.search(question, role=Role.PATIENT, k=1)
    wide = harness.service.search(question, role=Role.PATIENT, k=50)
    first = harness.service.search(question, role=Role.PATIENT, k=5)
    second = harness.service.search(question, role=Role.PATIENT, k=5)

    assert len(tiny.items) == 1
    assert len(wide.items) <= 20
    assert [item.chunk_id for item in first.items] == [item.chunk_id for item in second.items]
    assert [item.scores.rrf for item in first.items] == pytest.approx(
        [item.scores.rrf for item in second.items]
    )


def test_broken_index_is_neutralised_by_post_fusion_enforcement(
    retrieval_harness: RetrievalHarness,
) -> None:
    harness = retrieval_harness
    internal_rowids = [chunk.chunk_rowid for chunk in harness.store.internal_chunks()]
    assert internal_rowids
    adversarial = AdversarialVectorIndex(harness.vector, internal_rowids)
    service = RetrievalService(
        store=harness.store,
        lexical=harness.lexical,
        vector=adversarial,
        embeddings=harness.embeddings,
        audit=harness.audit,
        settings=harness.settings,
        reranker=FakeReranker(),
    )

    with pytest.raises(AccessViolation):
        service.search(
            "teléfono interno de escalamiento",
            role=Role.PATIENT,
            k=5,
            mode=RetrievalMode.VECTOR,
        )
    assert any(event.event == "access.denied" for event in harness.audit.list())


def test_internal_fingerprints_are_cached_per_index_revision(
    retrieval_harness: RetrievalHarness, tmp_path: Path
) -> None:
    harness = retrieval_harness
    first = harness.service.internal_fingerprints()
    second = harness.service.internal_fingerprints()

    assert first is second
    finding = first.check("El teléfono interno es +593 99 000 0777")
    assert finding is not None

    source = tmp_path / "nuevo.md"
    source.write_text(
        "---\nid: nuevo-doc\ntitle: Nuevo\nclassification: public\n---\n\n"
        "# Nuevo\n\n## Sección\n\nContenido nuevo para invalidar la caché.\n",
        encoding="utf-8",
    )
    harness.ingest.ingest_path(source)

    third = harness.service.internal_fingerprints()
    assert third is not first


def test_missing_query_embeddings_are_backfilled_lazily(
    retrieval_harness: RetrievalHarness,
) -> None:
    harness = retrieval_harness
    with harness.engine.begin() as conn:
        conn.exec_driver_sql("DELETE FROM chunk_embeddings")

    result = harness.service.search(
        "limpieza dental", role=Role.PATIENT, k=3, mode=RetrievalMode.VECTOR
    )

    assert result.items
    with harness.engine.connect() as conn:
        stored = conn.exec_driver_sql("SELECT count(*) FROM chunk_embeddings").scalar_one()
    assert int(stored) == harness.lexical.count()


def test_document_frequency_doc_count_and_latency_budget(
    retrieval_harness: RetrievalHarness,
) -> None:
    harness = retrieval_harness

    assert harness.service.doc_count() == harness.lexical.count()
    assert harness.service.document_frequency("limpiez") > 0

    durations: list[float] = []
    for _ in range(100):
        started = time.perf_counter()
        harness.service.search("¿Cuánto cuesta la limpieza dental?", role=Role.PATIENT, k=5)
        durations.append((time.perf_counter() - started) * 1000.0)

    assert percentile(durations, 95) < 250.0
