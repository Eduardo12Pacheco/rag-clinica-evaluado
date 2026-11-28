"""sqlite-vec index with brute-force fallback selection (D6, S13, S19)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine

from clinic_rag.adapters.storage.engine import make_engine, run_migrations
from clinic_rag.adapters.storage.tables import ChunkRow, DocumentRow
from clinic_rag.adapters.storage.vector_index import (
    BruteForceIndex,
    SqliteVecIndex,
    make_vector_index,
    vec_table_name,
)
from clinic_rag.application.ports import EmbeddingWrite
from clinic_rag.domain.models import EmbeddingProfile

PROFILE = EmbeddingProfile(provider="fake", model="hash", dim=2)


def _vector(*values: float) -> tuple[float, ...]:
    array = np.array(values, dtype=np.float32)
    array /= np.linalg.norm(array)
    return tuple(float(value) for value in array)


def _require_vec(engine: Engine) -> None:
    if not engine.info["vec_available"]:
        pytest.skip("interpreter cannot load SQLite extensions; SqliteVecIndex needs vec0")


def _seed_chunks(engine: Engine, count: int, *, internal: set[int] | None = None) -> list[int]:
    internal = internal or set()
    rowids: list[int] = []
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
        for index in range(count):
            clarification = "internal" if index in internal else "public"
            result = conn.execute(
                ChunkRow.__table__.insert().values(
                    chunk_id=f"doc:v1:{index:04d}:deadbeef",
                    document_id="doc",
                    version=1,
                    ordinal=index,
                    text=f"chunk {index}",
                    index_text=f"chunk {index}",
                    start_char=0,
                    end_char=7,
                    heading_path=[],
                    page=None,
                    classification=clarification,
                    clearance=1 if clarification == "internal" else 0,
                    token_estimate=2,
                    risk_flags=[],
                    chunker="markdown_600",
                    content_hash="h",
                    created_at="2026-01-01T00:00:00.000Z",
                )
            )
            rowids.append(int(result.inserted_primary_key[0]))
    return rowids


def test_ensure_registers_profile_and_creates_vec_table(storage_engine: Engine) -> None:
    _require_vec(storage_engine)
    index = SqliteVecIndex(storage_engine)
    index.ensure(PROFILE)

    with storage_engine.connect() as conn:
        profiles = conn.execute(text("SELECT id, dim FROM embedding_profiles")).fetchall()
        table = conn.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE name = ?", (vec_table_name(PROFILE),)
        ).fetchone()
    assert profiles == [(PROFILE.id, PROFILE.dim)]
    assert table is not None


def test_upsert_and_search_nearest_neighbour(storage_engine: Engine) -> None:
    _require_vec(storage_engine)
    rowids = _seed_chunks(storage_engine, 3)
    index = SqliteVecIndex(storage_engine)
    vectors = [_vector(1, 0), _vector(0, 1), _vector(1, 1)]
    index.upsert(
        PROFILE,
        [
            EmbeddingWrite(chunk_rowid=rowid, vector=vector, clearance=0)
            for rowid, vector in zip(rowids, vectors, strict=True)
        ],
    )

    hits = index.search(PROFILE, _vector(1, 0), limit=2, max_clearance=0)

    assert [hit.chunk_rowid for hit in hits] == [rowids[0], rowids[2]]
    assert hits[0].score == pytest.approx(1.0, abs=1e-5)


def test_clearance_filter_applies_in_vec_sql(storage_engine: Engine) -> None:
    _require_vec(storage_engine)
    rowids = _seed_chunks(storage_engine, 2, internal={1})
    index = SqliteVecIndex(storage_engine)
    index.upsert(
        PROFILE,
        [
            EmbeddingWrite(chunk_rowid=rowids[0], vector=_vector(1, 0), clearance=0),
            EmbeddingWrite(chunk_rowid=rowids[1], vector=_vector(1, 0), clearance=1),
        ],
    )

    patient = index.search(PROFILE, _vector(1, 0), limit=10, max_clearance=0)
    operator = index.search(PROFILE, _vector(1, 0), limit=10, max_clearance=1)

    assert [hit.chunk_rowid for hit in patient] == [rowids[0]]
    assert {hit.chunk_rowid for hit in operator} == {rowids[0], rowids[1]}


def test_delete_and_rebuild(storage_engine: Engine) -> None:
    _require_vec(storage_engine)
    rowids = _seed_chunks(storage_engine, 2)
    index = SqliteVecIndex(storage_engine)
    index.upsert(
        PROFILE,
        [
            EmbeddingWrite(chunk_rowid=rowids[0], vector=_vector(1, 0), clearance=0),
            EmbeddingWrite(chunk_rowid=rowids[1], vector=_vector(0, 1), clearance=0),
        ],
    )

    index.delete(PROFILE, [rowids[0]])
    assert [hit.chunk_rowid for hit in index.search(PROFILE, _vector(1, 0), 5, 0)] == [rowids[1]]

    index.upsert(
        PROFILE, [EmbeddingWrite(chunk_rowid=rowids[0], vector=_vector(1, 0), clearance=0)]
    )
    with storage_engine.begin() as conn:
        conn.exec_driver_sql(f"DELETE FROM {vec_table_name(PROFILE)}")  # noqa: S608
    assert index.rebuild(PROFILE) == 2
    assert {hit.chunk_rowid for hit in index.search(PROFILE, _vector(1, 0), 5, 0)} == set(rowids)


def test_make_vector_index_selects_fallback(tmp_path: Path) -> None:
    path = tmp_path / "clinic.db"
    engine = make_engine(path)
    run_migrations(engine)
    assert isinstance(make_vector_index(engine), SqliteVecIndex) == engine.info["vec_available"]

    engine.info["vec_available"] = False
    assert isinstance(make_vector_index(engine), BruteForceIndex)


def test_brute_force_search_uses_cosine_and_clearance(storage_engine: Engine) -> None:
    rowids = _seed_chunks(storage_engine, 2, internal={1})
    index = BruteForceIndex(storage_engine)
    index.upsert(
        PROFILE,
        [
            EmbeddingWrite(chunk_rowid=rowids[0], vector=_vector(1, 0), clearance=0),
            EmbeddingWrite(chunk_rowid=rowids[1], vector=_vector(0, 1), clearance=1),
        ],
    )

    hits = index.search(PROFILE, _vector(1, 0), limit=5, max_clearance=0)
    all_hits = index.search(PROFILE, _vector(1, 0), limit=5, max_clearance=1)

    assert [hit.chunk_rowid for hit in hits] == [rowids[0]]
    assert all_hits[0].chunk_rowid == rowids[0]
    assert all_hits[0].score == pytest.approx(1.0)
    assert index.rebuild(PROFILE) == 2


def test_backend_label_and_table_name() -> None:
    profile = EmbeddingProfile(provider="Ollama", model="bge-m3", dim=1024)
    assert vec_table_name(profile) == "vec_ollama_bge_m3_1024"


def test_failed_extension_load_uses_bruteforce(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "clinic.db")
    run_migrations(engine)
    engine.info["vec_available"] = False
    assert make_vector_index(engine).backend == "bruteforce"


def test_vec_extension_is_actually_usable(storage_engine: Engine) -> None:
    if not storage_engine.info["vec_available"]:  # pragma: no cover
        pytest.skip("interpreter cannot load SQLite extensions")
    with storage_engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT vec_version()").scalar_one().startswith("v")
