"""SQLite FTS5 lexical index (D7, S13).

The analyzer is shared with queries: stored text is tokenised, stemmed and
accent-folded before insertion, and query tokens arrive already analyzed. Each
MATCH string quotes every token and joins them with ``OR`` so user punctuation
can never change FTS5 operator semantics.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.engine import Connection, Engine

from clinic_rag.application.ports import ChunkRecord, Hit
from clinic_rag.domain.text import analyze

MAX_QUERY_TOKENS = 40


def _placeholders(count: int) -> str:
    return ", ".join("?" for _ in range(count))


def _match_query(tokens: Sequence[str]) -> str:
    unique = list(dict.fromkeys(token for token in tokens if token))
    quoted = [f'"{token.replace(chr(34), chr(34) * 2)}"' for token in unique[:MAX_QUERY_TOKENS]]
    return " OR ".join(quoted)


def write_fts_rows(
    conn: Connection,
    rows: Sequence[tuple[int, str, int]],
    *,
    stem: bool = True,
) -> None:
    """Delete then insert ``(rowid, index_text, clearance)`` rows in one connection."""
    if not rows:
        return
    rowids = [rowid for rowid, _, _ in rows]
    conn.exec_driver_sql(
        f"DELETE FROM chunks_fts WHERE rowid IN ({_placeholders(len(rowids))})",  # noqa: S608

        tuple(rowids),
    )
    for rowid, index_text, clearance in rows:
        tokens = analyze(index_text, stem=stem)
        conn.exec_driver_sql(
            "INSERT INTO chunks_fts(rowid, index_text, clearance) VALUES (?, ?, ?)",
            (rowid, " ".join(tokens), clearance),
        )


def delete_fts_rows(conn: Connection, chunk_rowids: Sequence[int]) -> None:
    """Delete FTS rows by SQLite chunk rowid."""
    if not chunk_rowids:
        return
    conn.exec_driver_sql(
        f"DELETE FROM chunks_fts WHERE rowid IN ({_placeholders(len(chunk_rowids))})",  # noqa: S608

        tuple(chunk_rowids),
    )


class Fts5Index:
    """BM25 index over ``chunks_fts``."""

    def __init__(self, engine: Engine, *, stem: bool = True) -> None:
        self._engine = engine
        self._stem = stem

    def index_chunks(self, rows: Sequence[ChunkRecord]) -> None:
        """Insert or replace chunks in the lexical index."""
        payload = [(row.chunk_rowid, row.index_text, row.clearance) for row in rows]
        with self._engine.begin() as conn:
            write_fts_rows(conn, payload, stem=self._stem)

    def delete_chunks(self, chunk_rowids: Sequence[int]) -> None:
        """Delete chunks from the lexical index."""
        with self._engine.begin() as conn:
            delete_fts_rows(conn, chunk_rowids)

    def search(self, tokens: Sequence[str], limit: int, max_clearance: int) -> list[Hit]:
        """Return BM25 hits readable at ``max_clearance``."""
        match = _match_query(tokens)
        if not match or limit <= 0:
            return []
        with self._engine.connect() as conn:
            rows = conn.exec_driver_sql(
                "SELECT rowid, bm25(chunks_fts) AS score FROM chunks_fts "
                "WHERE chunks_fts MATCH ? AND clearance <= ? ORDER BY score LIMIT ?",
                (match, max_clearance, limit),
            ).fetchall()
        return [Hit(chunk_rowid=int(row[0]), score=-float(row[1])) for row in rows]

    def document_frequency(self, token: str) -> int:
        """Return the number of indexed chunks containing an analyzed token."""
        if not token:
            return 0
        with self._engine.connect() as conn:
            value = conn.exec_driver_sql(
                "SELECT doc FROM chunks_fts_vocab WHERE term = ?",
                (token,),
            ).scalar_one_or_none()
        return int(value or 0)

    def count(self) -> int:
        """Return the number of indexed chunks."""
        with self._engine.connect() as conn:
            return int(conn.exec_driver_sql("SELECT count(*) FROM chunks_fts").scalar_one())


__all__ = ["Fts5Index", "delete_fts_rows", "write_fts_rows"]
