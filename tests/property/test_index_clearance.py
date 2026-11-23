"""Index clearance invariants over random corpora, queries and vectors (S13, S17)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from sqlalchemy.engine import Engine

from clinic_rag.adapters.storage.engine import make_engine, run_migrations
from clinic_rag.adapters.storage.lexical_index import Fts5Index
from clinic_rag.adapters.storage.tables import ChunkRow, DocumentRow
from clinic_rag.adapters.storage.vector_index import (
    BruteForceIndex,
    SqliteVecIndex,
    vec_table_name,
)
from clinic_rag.application.ports import ChunkRecord, EmbeddingWrite
from clinic_rag.domain.models import Classification, EmbeddingProfile

PROFILE = EmbeddingProfile(provider="fake", model="property", dim=4)
WORDS = ["limpieza", "dental", "horario", "sábado", "precio", "seguro", "interno", "recepción"]
TEXT = st.builds(
    lambda first, second: f"{first} {second}",
    st.sampled_from(WORDS),
    st.sampled_from(WORDS),
)


@pytest.fixture(scope="module")
def property_engine(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Engine]:
    path = tmp_path_factory.mktemp("property") / "index.db"
    engine = make_engine(path)
    run_migrations(engine)
    if engine.info["vec_available"]:
        SqliteVecIndex(engine).ensure(PROFILE)
    yield engine
    engine.dispose()


def _reset(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.exec_driver_sql("DELETE FROM chunk_embeddings")
        conn.exec_driver_sql("DELETE FROM chunks_fts")
        if conn.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (vec_table_name(PROFILE),),
        ).fetchone():
            conn.exec_driver_sql(f"DELETE FROM {vec_table_name(PROFILE)}")  # noqa: S608
        conn.exec_driver_sql("DELETE FROM chunks")
        conn.exec_driver_sql("DELETE FROM documents")
        conn.exec_driver_sql("DELETE FROM embedding_profiles")


def _seed(engine: Engine, corpus: list[tuple[bool, str]]) -> dict[int, int]:
    clearances: dict[int, int] = {}
    with engine.begin() as conn:
        conn.execute(
            DocumentRow.__table__.insert().values(
                id="doc",
                title="Doc",
                classification="public",
                source_type="markdown",
                status="active",
                current_version=1,
                content_hash="h",
                metadata={},
                created_at="2026-01-01T00:00:00.000Z",
                updated_at="2026-01-01T00:00:00.000Z",
            )
        )
        for ordinal, (internal, text) in enumerate(corpus):
            clearance = 1 if internal else 0
            result = conn.execute(
                ChunkRow.__table__.insert().values(
                    chunk_id=f"doc:v1:{ordinal:04d}:deadbeef",
                    document_id="doc",
                    version=1,
                    ordinal=ordinal,
                    text=text,
                    index_text=text,
                    start_char=0,
                    end_char=len(text),
                    heading_path=[],
                    page=None,
                    classification="internal" if internal else "public",
                    clearance=clearance,
                    token_estimate=len(text.split()),
                    risk_flags=[],
                    chunker="markdown_600",
                    content_hash="h",
                    created_at="2026-01-01T00:00:00.000Z",
                )
            )
            rowid = int(result.inserted_primary_key[0])
            clearances[rowid] = clearance
    return clearances


def _index_rows(engine: Engine, clearances: dict[int, int], vector: list[float]) -> None:
    rows = [
        ChunkRecord(
            chunk_rowid=rowid,
            chunk_id=f"doc:v1:{ordinal:04d}:deadbeef",
            document_id="doc",
            version=1,
            ordinal=ordinal,
            text="text",
            index_text="limpieza dental horario",
            start=0,
            end=4,
            classification=Classification.INTERNAL if clearance else Classification.PUBLIC,
            clearance=clearance,
        )
        for ordinal, (rowid, clearance) in enumerate(clearances.items())
    ]
    Fts5Index(engine).index_chunks(rows)
    index = SqliteVecIndex(engine) if engine.info["vec_available"] else BruteForceIndex(engine)
    index.upsert(
        PROFILE,
        [
            EmbeddingWrite(
                chunk_rowid=rowid,
                vector=tuple(vector),
                clearance=clearance,
            )
            for index, (rowid, clearance) in enumerate(clearances.items())
        ],
    )


@settings(max_examples=300, deadline=None)
@given(
    corpus=st.lists(
        st.tuples(st.booleans(), TEXT),
        min_size=1,
        max_size=12,
    ),
    query=st.lists(st.sampled_from(WORDS), min_size=0, max_size=5),
    vector=st.lists(
        st.floats(-1.0, 1.0, allow_nan=False, allow_infinity=False), min_size=4, max_size=4
    ),
    max_clearance=st.integers(0, 1),
    limit=st.integers(1, 8),
)
def test_both_indexes_respect_clearance_and_limit(  # noqa: PLR0913, PLR0917
    property_engine: Engine,
    corpus: list[tuple[bool, str]],
    query: list[str],
    vector: list[float],
    max_clearance: int,
    limit: int,
) -> None:
    _reset(property_engine)
    clearances = _seed(property_engine, corpus)
    _index_rows(property_engine, clearances, vector)

    lexical_hits = Fts5Index(property_engine).search(
        query, limit=limit, max_clearance=max_clearance
    )
    vector_index = (
        SqliteVecIndex(property_engine)
        if property_engine.info["vec_available"]
        else BruteForceIndex(property_engine)
    )
    vector_hits = vector_index.search(PROFILE, vector, limit=limit, max_clearance=max_clearance)

    for hits in (lexical_hits, vector_hits):
        assert len(hits) <= limit
        assert all(clearances[hit.chunk_rowid] <= max_clearance for hit in hits)


@settings(max_examples=100, deadline=None)
@given(
    corpus=st.lists(
        st.tuples(st.booleans(), TEXT),
        min_size=1,
        max_size=8,
    ),
    limit=st.integers(1, 5),
)
def test_patient_clearance_never_returns_internal_rows(
    property_engine: Engine,
    corpus: list[tuple[bool, str]],
    limit: int,
) -> None:
    _reset(property_engine)
    vector = [0.25, 0.5, 0.75, 1.0]
    clearances = _seed(property_engine, corpus)
    _index_rows(property_engine, clearances, vector)

    lexical_hits = Fts5Index(property_engine).search(["limpieza"], limit, 0)
    vector_index = (
        SqliteVecIndex(property_engine)
        if property_engine.info["vec_available"]
        else BruteForceIndex(property_engine)
    )
    vector_hits = vector_index.search(PROFILE, vector, limit, 0)

    assert all(clearances[hit.chunk_rowid] == 0 for hit in lexical_hits)
    assert all(clearances[hit.chunk_rowid] == 0 for hit in vector_hits)


def test_reset_helper_does_not_leave_rows(property_engine: Engine) -> None:
    _reset(property_engine)
    vector = [1.0, 0.0, 0.0, 0.0]
    clearances = _seed(property_engine, [(False, "limpieza dental")])
    _index_rows(property_engine, clearances, vector)
    with property_engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT count(*) FROM chunks").scalar_one() == 1
