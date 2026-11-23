"""Vector indexes: sqlite-vec ``vec0`` and a NumPy brute-force fallback (D6, S13).

``chunk_embeddings`` is the source of truth: both adapters write it and
``rebuild`` reconstructs the derived ``vec_<slug>`` table from it. The fallback
applies the same clearance filter and the same ``(-score, rowid)`` ordering as
the extension, which the parity test pins.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal, cast

import numpy as np
import sqlite_vec
from sqlalchemy.engine import Connection, Engine

from clinic_rag.application.ports import EmbeddingWrite, Hit
from clinic_rag.domain.ids import profile_slug
from clinic_rag.domain.models import EmbeddingProfile


def vec_table_name(profile: EmbeddingProfile) -> str:
    """Return the ``vec_<slug>`` table name of an embedding profile."""
    return f"vec_{profile_slug(profile.id)}"


def serialize_vector(vector: Sequence[float]) -> bytes:
    """Serialize a vector as little-endian float32 bytes."""
    return cast(bytes, sqlite_vec.serialize_float32([float(value) for value in vector]))


def deserialize_vector(blob: bytes) -> np.ndarray[Any, np.dtype[np.float64]]:
    """Deserialize float32 bytes into a float64 NumPy vector."""
    return np.frombuffer(blob, dtype="<f4").astype(np.float64)


def _placeholders(count: int) -> str:
    return ", ".join("?" for _ in range(count))


def _table_exists(conn: Connection, name: str) -> bool:
    row = conn.exec_driver_sql(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone()
    return row is not None


def ensure_profile(conn: Connection, profile: EmbeddingProfile) -> None:
    """Register the embedding profile, rejecting a dimension change."""
    row = conn.exec_driver_sql(
        "SELECT provider, model, dim FROM embedding_profiles WHERE id = ?", (profile.id,)
    ).fetchone()
    if row is None:
        conn.exec_driver_sql(
            "INSERT INTO embedding_profiles(id, provider, model, dim, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                profile.id,
                profile.provider,
                profile.model,
                profile.dim,
                "1970-01-01T00:00:00.000Z",
            ),
        )
    elif int(row[2]) != profile.dim:
        raise ValueError(
            f"embedding profile {profile.id} was registered with dim {row[2]}, got {profile.dim}"
        )


def write_embedding_rows(
    conn: Connection,
    profile: EmbeddingProfile,
    rows: Sequence[EmbeddingWrite],
    *,
    write_vec: bool,
) -> None:
    """Write ``chunk_embeddings`` and optionally the derived vec0 rows."""
    ensure_profile(conn, profile)
    table = vec_table_name(profile)
    has_vec = write_vec and _table_exists(conn, table)
    for row in rows:
        if len(row.vector) != profile.dim:
            raise ValueError(
                f"vector for chunk {row.chunk_rowid} has dim {len(row.vector)}, "
                f"expected {profile.dim}"
            )
        blob = serialize_vector(row.vector)
        conn.exec_driver_sql(
            "INSERT OR REPLACE INTO chunk_embeddings(chunk_rowid, profile_id, vector) "
            "VALUES (?, ?, ?)",
            (row.chunk_rowid, profile.id, blob),
        )
        if has_vec:
            conn.exec_driver_sql(
                f"DELETE FROM {table} WHERE chunk_rowid = ?",  # noqa: S608
                (row.chunk_rowid,),
            )
            conn.exec_driver_sql(
                f"INSERT INTO {table}(chunk_rowid, embedding, clearance) VALUES (?, ?, ?)",  # noqa: S608
                (row.chunk_rowid, blob, row.clearance),
            )


def delete_embedding_rows(
    conn: Connection,
    profile: EmbeddingProfile,
    chunk_rowids: Sequence[int],
    *,
    delete_vec: bool,
) -> None:
    """Delete embeddings and optionally their derived vec0 rows."""
    if not chunk_rowids:
        return
    placeholders = _placeholders(len(chunk_rowids))
    conn.exec_driver_sql(
        f"DELETE FROM chunk_embeddings WHERE profile_id = ? AND chunk_rowid IN ({placeholders})",  # noqa: S608
        (profile.id, *chunk_rowids),
    )
    table = vec_table_name(profile)
    if delete_vec and _table_exists(conn, table):
        conn.exec_driver_sql(
            f"DELETE FROM {table} WHERE chunk_rowid IN ({placeholders})",  # noqa: S608
            tuple(chunk_rowids),
        )


def delete_profile_embeddings(
    conn: Connection,
    profile_id: str,
    chunk_rowids: Sequence[int],
    *,
    delete_vec: bool,
) -> None:
    """Delete embeddings for a profile id without a full profile object."""
    if not chunk_rowids:
        return
    placeholders = _placeholders(len(chunk_rowids))
    conn.exec_driver_sql(
        f"DELETE FROM chunk_embeddings WHERE profile_id = ? AND chunk_rowid IN ({placeholders})",  # noqa: S608
        (profile_id, *chunk_rowids),
    )
    if delete_vec:
        slug = profile_slug(profile_id)
        table = f"vec_{slug}"
        if _table_exists(conn, table):
            conn.exec_driver_sql(
                f"DELETE FROM {table} WHERE chunk_rowid IN ({placeholders})",  # noqa: S608
                tuple(chunk_rowids),
            )


class SqliteVecIndex:
    """Vector index backed by the ``sqlite-vec`` extension."""

    backend: Literal["sqlite-vec", "bruteforce"] = "sqlite-vec"

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def ensure(self, profile: EmbeddingProfile) -> None:
        """Create the vec0 table and register the profile when needed."""
        if profile.dim <= 0:
            raise ValueError("embedding dimension must be positive")
        table = vec_table_name(profile)
        with self._engine.begin() as conn:
            ensure_profile(conn, profile)
            conn.exec_driver_sql(
                f"CREATE VIRTUAL TABLE IF NOT EXISTS {table} USING vec0("
                f"chunk_rowid integer primary key, embedding float[{profile.dim}] "
                "distance_metric=cosine, clearance integer)"
            )

    def upsert(self, profile: EmbeddingProfile, rows: Sequence[EmbeddingWrite]) -> None:
        """Insert or replace vectors and their derived index rows."""
        self.ensure(profile)
        with self._engine.begin() as conn:
            write_embedding_rows(conn, profile, rows, write_vec=True)

    def delete(self, profile: EmbeddingProfile, chunk_rowids: Sequence[int]) -> None:
        """Delete vectors by chunk rowid."""
        with self._engine.begin() as conn:
            delete_embedding_rows(conn, profile, chunk_rowids, delete_vec=True)

    def search(
        self,
        profile: EmbeddingProfile,
        vector: Sequence[float],
        limit: int,
        max_clearance: int,
    ) -> list[Hit]:
        """Return cosine nearest neighbours readable at ``max_clearance``."""
        if limit <= 0:
            return []
        table = vec_table_name(profile)
        with self._engine.connect() as conn:
            if not _table_exists(conn, table):
                return []
            rows = conn.exec_driver_sql(
                f"SELECT chunk_rowid, distance FROM {table} "  # noqa: S608
                "WHERE embedding MATCH ? AND k = ? AND clearance <= ? "
                "ORDER BY distance",
                (serialize_vector(vector), limit, max_clearance),
            ).fetchall()
        return [
            Hit(
                chunk_rowid=int(row[0]),
                score=0.0 if row[1] is None else 1.0 - float(row[1]),
            )
            for row in rows
        ]

    def rebuild(self, profile: EmbeddingProfile) -> int:
        """Rebuild the vec0 table from ``chunk_embeddings``."""
        self.ensure(profile)
        table = vec_table_name(profile)
        with self._engine.begin() as conn:
            rows = conn.exec_driver_sql(
                "SELECT ce.chunk_rowid, ce.vector, c.clearance "
                "FROM chunk_embeddings ce JOIN chunks c ON c.id = ce.chunk_rowid "
                "WHERE ce.profile_id = ?",
                (profile.id,),
            ).fetchall()
            conn.exec_driver_sql(f"DELETE FROM {table}")  # noqa: S608
            for rowid, blob, clearance in rows:
                conn.exec_driver_sql(
                    f"INSERT INTO {table}(chunk_rowid, embedding, clearance) VALUES (?, ?, ?)",  # noqa: S608
                    (int(rowid), blob, int(clearance)),
                )
        return len(rows)


class BruteForceIndex:
    """NumPy cosine fallback used whenever the SQLite extension cannot load."""

    backend: Literal["sqlite-vec", "bruteforce"] = "bruteforce"

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def ensure(self, profile: EmbeddingProfile) -> None:
        """Register the profile; ``chunk_embeddings`` is already the index."""
        if profile.dim <= 0:
            raise ValueError("embedding dimension must be positive")
        with self._engine.begin() as conn:
            ensure_profile(conn, profile)

    def upsert(self, profile: EmbeddingProfile, rows: Sequence[EmbeddingWrite]) -> None:
        """Insert or replace vectors in ``chunk_embeddings``."""
        self.ensure(profile)
        with self._engine.begin() as conn:
            write_embedding_rows(conn, profile, rows, write_vec=False)

    def delete(self, profile: EmbeddingProfile, chunk_rowids: Sequence[int]) -> None:
        """Delete vectors by chunk rowid."""
        with self._engine.begin() as conn:
            delete_embedding_rows(conn, profile, chunk_rowids, delete_vec=False)

    def search(
        self,
        profile: EmbeddingProfile,
        vector: Sequence[float],
        limit: int,
        max_clearance: int,
    ) -> list[Hit]:
        """Return cosine nearest neighbours readable at ``max_clearance``."""
        if limit <= 0:
            return []
        query = np.asarray(vector, dtype=np.float64)
        norm = float(np.linalg.norm(query))
        if norm == 0.0:
            return []
        query = query / norm
        with self._engine.connect() as conn:
            rows = conn.exec_driver_sql(
                "SELECT ce.chunk_rowid, ce.vector FROM chunk_embeddings ce "
                "JOIN chunks c ON c.id = ce.chunk_rowid "
                "WHERE ce.profile_id = ? AND c.clearance <= ?",
                (profile.id, max_clearance),
            ).fetchall()
        scored: list[tuple[float, int]] = []
        for rowid, blob in rows:
            candidate = deserialize_vector(blob)
            if candidate.shape != query.shape:
                raise ValueError(
                    f"stored vector for chunk {rowid} has dim {candidate.size}, "
                    f"query has dim {query.size}"
                )
            candidate_norm = float(np.linalg.norm(candidate))
            score = (
                0.0 if candidate_norm == 0.0 else float(np.dot(query, candidate) / candidate_norm)
            )
            scored.append((score, int(rowid)))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [Hit(chunk_rowid=rowid, score=score) for score, rowid in scored[:limit]]

    def rebuild(self, profile: EmbeddingProfile) -> int:
        """Return the number of vectors; the source table needs no rebuild."""
        with self._engine.connect() as conn:
            return int(
                conn.exec_driver_sql(
                    "SELECT count(*) FROM chunk_embeddings WHERE profile_id = ?",
                    (profile.id,),
                ).scalar_one()
            )


def make_vector_index(engine: Engine) -> SqliteVecIndex | BruteForceIndex:
    """Pick sqlite-vec when the connection load succeeded, else the fallback."""
    info = getattr(engine, "info", {})
    if info.get("vec_available", False):
        return SqliteVecIndex(engine)
    return BruteForceIndex(engine)


__all__ = [
    "BruteForceIndex",
    "SqliteVecIndex",
    "delete_embedding_rows",
    "delete_profile_embeddings",
    "deserialize_vector",
    "ensure_profile",
    "make_vector_index",
    "serialize_vector",
    "vec_table_name",
    "write_embedding_rows",
]
