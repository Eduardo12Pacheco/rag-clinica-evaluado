"""FTS5 lexical index: analyzer parity, OR semantics, clearance (D7, S13)."""

from __future__ import annotations

import pytest
from sqlalchemy.engine import Engine

from clinic_rag.adapters.storage.lexical_index import Fts5Index
from clinic_rag.application.ports import ChunkRecord
from clinic_rag.domain.models import Classification
from clinic_rag.domain.text import analyze


def _chunk(
    rowid: int,
    text: str,
    *,
    classification: Classification = Classification.PUBLIC,
    index_text: str | None = None,
) -> ChunkRecord:
    clearance = 0 if classification is Classification.PUBLIC else 1
    return ChunkRecord(
        chunk_rowid=rowid,
        chunk_id=f"doc:v1:{rowid:04d}:deadbeef",
        document_id="doc",
        version=1,
        ordinal=rowid,
        text=text,
        index_text=index_text or text,
        start=0,
        end=len(text),
        classification=classification,
        clearance=clearance,
    )


def test_accent_folding_matches_limpieza_and_limpieza_accented(storage_engine: Engine) -> None:
    index = Fts5Index(storage_engine)
    index.index_chunks([_chunk(1, "Limpiéza dental completa")])

    hits = index.search(analyze("limpieza"), limit=10, max_clearance=0)

    assert [hit.chunk_rowid for hit in hits] == [1]
    assert hits[0].score > 0


def test_spanish_stemming_matches_cancelar_and_cancelacion(storage_engine: Engine) -> None:
    index = Fts5Index(storage_engine)
    index.index_chunks([_chunk(1, "La cancelación requiere aprobación")])

    assert [hit.chunk_rowid for hit in index.search(analyze("cancelar"), 10, 0)] == [1]


def test_fold_only_analyzer_skips_stemming(storage_engine: Engine) -> None:
    index = Fts5Index(storage_engine, stem=False)
    index.index_chunks([_chunk(1, "La cancelación requiere aprobación")])

    assert index.search(analyze("cancelar", stem=False), 10, 0) == []
    assert [hit.chunk_rowid for hit in index.search(analyze("cancelación", stem=False), 10, 0)] == [
        1
    ]


def test_or_semantics_returns_each_document_ordered_by_bm25(storage_engine: Engine) -> None:
    index = Fts5Index(storage_engine)
    index.index_chunks(
        [
            _chunk(1, "limpieza dental"),
            _chunk(2, "limpieza"),
            _chunk(3, "horario del sábado"),
        ]
    )

    hits = index.search(analyze("limpieza dental"), limit=10, max_clearance=0)

    assert {hit.chunk_rowid for hit in hits} == {1, 2}
    assert [hit.score for hit in hits] == sorted((hit.score for hit in hits), reverse=True)


def test_clearance_filter_never_returns_internal_rows(storage_engine: Engine) -> None:
    index = Fts5Index(storage_engine)
    index.index_chunks(
        [
            _chunk(1, "teléfono interno de recepción"),
            _chunk(2, "teléfono interno de recepción", classification=Classification.INTERNAL),
        ]
    )

    patient = index.search(analyze("teléfono interno recepción"), 10, 0)
    operator = index.search(analyze("teléfono interno recepción"), 10, 1)

    assert [hit.chunk_rowid for hit in patient] == [1]
    assert {hit.chunk_rowid for hit in operator} == {1, 2}


def test_limit_and_empty_tokens(storage_engine: Engine) -> None:
    index = Fts5Index(storage_engine)
    index.index_chunks([_chunk(1, "limpieza"), _chunk(2, "limpieza dental")])

    assert len(index.search(analyze("limpieza"), 1, 0)) == 1
    assert index.search([], 10, 0) == []


@pytest.mark.parametrize(
    "tokens",
    [
        ['"', "AND", "OR", "NOT", "*"],
        ["limpieza", '"dental"'],
        ["(limpieza)", "café", "--", ";"],
    ],
)
def test_fts_operators_never_raise(storage_engine: Engine, tokens: list[str]) -> None:
    index = Fts5Index(storage_engine)
    index.index_chunks([_chunk(1, "limpieza dental café")])

    index.search(tokens, 10, 0)


def test_document_frequency_count_and_delete(storage_engine: Engine) -> None:
    index = Fts5Index(storage_engine)
    index.index_chunks([_chunk(1, "limpieza dental"), _chunk(2, "limpieza profunda")])

    assert index.document_frequency("limpiez") == 2
    assert index.document_frequency("inexistente") == 0
    assert index.count() == 2

    index.delete_chunks([1])

    assert index.count() == 1
    assert [hit.chunk_rowid for hit in index.search(analyze("limpieza"), 10, 0)] == [2]


def test_reindex_same_row_is_not_duplicated(storage_engine: Engine) -> None:
    index = Fts5Index(storage_engine)
    index.index_chunks([_chunk(1, "limpieza")])
    index.index_chunks([_chunk(1, "limpieza dental")])

    assert index.count() == 1
    hits = index.search(analyze("limpieza"), 10, 0)
    assert [hit.chunk_rowid for hit in hits] == [1]
    assert hits[0].score == pytest.approx(1e-06)
