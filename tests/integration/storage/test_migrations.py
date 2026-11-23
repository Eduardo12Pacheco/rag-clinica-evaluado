"""Alembic 0001 contract: tables, indexes, FTS5, triggers (D21)."""

from __future__ import annotations

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from clinic_rag.adapters.storage.tables import Base

EXPECTED_TABLES = {
    "alembic_version",
    "documents",
    "document_versions",
    "chunks",
    "embedding_profiles",
    "chunk_embeddings",
    "chunks_fts",
    "chunks_fts_vocab",
    "ingest_runs",
    "audit_events",
    "traces",
    "conversations",
    "conversation_turns",
    "eval_runs",
    "experiment_runs",
    "settings_overrides",
}


def _table_names(engine: Engine) -> set[str]:
    with engine.connect() as conn:
        rows = conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return {row[0] for row in rows}


def test_migration_creates_every_table(storage_engine: Engine) -> None:
    assert _table_names(storage_engine) >= EXPECTED_TABLES


def test_metadata_matches_migrated_schema(storage_engine: Engine) -> None:
    with storage_engine.connect() as conn:
        context = MigrationContext.configure(conn)
        diffs = compare_metadata(context, Base.metadata)

    def relevant(diff: object) -> bool:
        text = repr(diff)
        return "chunks_fts" not in text and "vec_" not in text

    assert [diff for diff in diffs if relevant(diff)] == []


def test_chunks_indexes_exist(storage_engine: Engine) -> None:
    with storage_engine.connect() as conn:
        rows = conn.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='chunks'"
        ).fetchall()
    names = {row[0] for row in rows}
    assert {"ix_chunks_document_id", "ix_chunks_classification"} <= names


def test_fts5_table_and_vocab_exist(storage_engine: Engine) -> None:
    with storage_engine.connect() as conn:
        sql = conn.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE name='chunks_fts'"
        ).scalar_one()
        conn.exec_driver_sql(
            "INSERT INTO chunks_fts(rowid, index_text, clearance) VALUES (1, 'limpieza dental', 0)"
        )
        df = conn.exec_driver_sql(
            "SELECT doc FROM chunks_fts_vocab WHERE term = 'limpieza'"
        ).scalar_one()
    assert "fts5" in sql.lower()
    assert "remove_diacritics 2" in sql
    assert df == 1


def test_audit_triggers_reject_update_and_delete(storage_engine: Engine) -> None:
    with storage_engine.connect() as conn:
        conn.exec_driver_sql(
            "INSERT INTO audit_events(ts, actor, event, subject, data, prev_hash, hash)"
            " VALUES ('2026-01-01T00:00:00.000Z', 'test', 'test.event', NULL, '{}', ?, 'x')",
            ("0" * 64,),
        )
        conn.commit()

        with pytest.raises(IntegrityError, match="append-only"):
            conn.exec_driver_sql("UPDATE audit_events SET actor = 'tampered'")
        conn.rollback()
        with pytest.raises(IntegrityError, match="append-only"):
            conn.exec_driver_sql("DELETE FROM audit_events")
        conn.rollback()
