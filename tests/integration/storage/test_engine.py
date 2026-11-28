"""Engine, PRAGMAs, sqlite-vec loading and checkpointer (D6, D21)."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from clinic_rag.adapters.storage.engine import (
    create_checkpointer,
    make_engine,
    run_migrations,
)


def test_engine_applies_sqlite_pragmas(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "nested" / "clinic.db")

    with engine.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA journal_mode").scalar_one().lower() == "wal"
        assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        assert conn.exec_driver_sql("PRAGMA busy_timeout").scalar_one() == 5000
        assert conn.exec_driver_sql("PRAGMA synchronous").scalar_one() == 1

    assert (tmp_path / "nested" / "clinic.db").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX mode bits")
def test_engine_creates_private_data_directory(tmp_path: Path) -> None:
    data_dir = tmp_path / "private"
    make_engine(data_dir / "clinic.db")

    assert data_dir.stat().st_mode & 0o777 == 0o700


def test_engine_reports_vector_backend(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "clinic.db")

    assert isinstance(engine.info["vec_available"], bool)


def test_load_vec_helper_works_or_falls_back(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "clinic.db")
    with engine.connect() as conn:
        if engine.info["vec_available"]:
            assert conn.exec_driver_sql("SELECT vec_version()").scalar_one().startswith("v")
        else:  # pragma: no cover - exercised only on interpreters without extension support
            # SQLAlchemy wraps the sqlite3 error, so the expected type is its OperationalError.
            with pytest.raises(OperationalError):
                conn.exec_driver_sql("SELECT vec_version()")


def test_run_migrations_is_idempotent(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "clinic.db")

    run_migrations(engine)
    run_migrations(engine)

    with engine.connect() as conn:
        versions = conn.exec_driver_sql("SELECT version_num FROM alembic_version").fetchall()
    assert versions == [("0002_auth",)]


def test_create_checkpointer_persists_for_a_thread(tmp_path: Path) -> None:
    saver = create_checkpointer(tmp_path)
    saver.setup()

    assert (tmp_path / "checkpoints.sqlite").exists()
    raw = sqlite3.connect(tmp_path / "checkpoints.sqlite")
    try:
        tables = {
            row[0] for row in raw.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
    finally:
        raw.close()
    assert {"checkpoints", "writes"} <= tables


def test_make_engine_is_usable_after_dispose(tmp_path: Path) -> None:
    path = tmp_path / "clinic.db"
    engine = make_engine(path)
    run_migrations(engine)
    engine.dispose()

    reopened = make_engine(path)
    with reopened.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM documents")).scalar_one() == 0
    reopened.dispose()
