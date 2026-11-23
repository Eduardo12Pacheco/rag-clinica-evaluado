"""sqlite-vec and brute-force must return the same top-5 on the same corpus (S13)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from sqlalchemy.engine import Engine

from clinic_rag.adapters.storage.engine import make_engine, run_migrations
from clinic_rag.adapters.storage.tables import ChunkRow, DocumentRow
from clinic_rag.adapters.storage.vector_index import (
    BruteForceIndex,
    SqliteVecIndex,
    ensure_profile,
    make_vector_index,
)
from clinic_rag.application.ports import EmbeddingWrite
from clinic_rag.domain.models import EmbeddingProfile

PROFILE = EmbeddingProfile(provider="fake", model="parity", dim=16)


def _build_engine(path: Path) -> Engine:
    engine = make_engine(path)
    run_migrations(engine)
    rng = np.random.default_rng(20261122)
    vectors = rng.normal(size=(40, PROFILE.dim)).astype(np.float32)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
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
        ensure_profile(conn, PROFILE)
        for index, vector in enumerate(vectors):
            clearance = index % 2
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
                    classification="internal" if clearance else "public",
                    clearance=clearance,
                    token_estimate=2,
                    risk_flags=[],
                    chunker="markdown_600",
                    content_hash="h",
                    created_at="2026-01-01T00:00:00.000Z",
                )
            )
            rowid = int(result.inserted_primary_key[0])
            conn.exec_driver_sql(
                "INSERT INTO chunk_embeddings(chunk_rowid, profile_id, vector) VALUES (?, ?, ?)",
                (rowid, PROFILE.id, vector.astype("<f4").tobytes()),
            )
    return engine


def test_fallback_parity_top5_and_clearance(tmp_path: Path) -> None:
    vec_engine = _build_engine(tmp_path / "vec.db")
    if not vec_engine.info["vec_available"]:  # pragma: no cover
        pytest.skip("interpreter cannot load SQLite extensions")
    brute_engine = _build_engine(tmp_path / "brute.db")

    vec_index = make_vector_index(vec_engine)
    brute_engine.info["vec_available"] = False
    brute_index = make_vector_index(brute_engine)
    assert isinstance(vec_index, SqliteVecIndex)
    assert isinstance(brute_index, BruteForceIndex)
    vec_index.ensure(PROFILE)
    brute_index.ensure(PROFILE)

    with vec_engine.connect() as conn:
        rowids = [int(row[0]) for row in conn.exec_driver_sql("SELECT id FROM chunks ORDER BY id")]
        raw_vectors = {
            int(row[0]): np.frombuffer(row[1], dtype="<f4").astype(np.float64)
            for row in conn.exec_driver_sql(
                "SELECT chunk_rowid, vector FROM chunk_embeddings WHERE profile_id = ?",
                (PROFILE.id,),
            ).fetchall()
        }
        clearances = {
            int(row[0]): int(row[1])
            for row in conn.exec_driver_sql("SELECT id, clearance FROM chunks").fetchall()
        }

    rows = [
        EmbeddingWrite(
            chunk_rowid=rowid,
            vector=tuple(float(value) for value in raw_vectors[rowid]),
            clearance=clearances[rowid],
        )
        for rowid in rowids
    ]
    vec_index.upsert(PROFILE, rows)
    brute_index.upsert(PROFILE, rows)

    query = np.random.default_rng(7).normal(size=PROFILE.dim).astype(np.float32)
    query /= np.linalg.norm(query)
    for max_clearance in (0, 1):
        vec_hits = vec_index.search(PROFILE, query, limit=5, max_clearance=max_clearance)
        brute_hits = brute_index.search(PROFILE, query, limit=5, max_clearance=max_clearance)
        assert [hit.chunk_rowid for hit in vec_hits] == [hit.chunk_rowid for hit in brute_hits]
        assert all(clearances[hit.chunk_rowid] <= max_clearance for hit in vec_hits)
        assert all(clearances[hit.chunk_rowid] <= max_clearance for hit in brute_hits)
