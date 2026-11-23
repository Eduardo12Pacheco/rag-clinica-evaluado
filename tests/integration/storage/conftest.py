"""Shared storage fixtures."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.engine import Engine

from clinic_rag.adapters.storage.engine import make_engine, run_migrations


@pytest.fixture
def storage_engine(tmp_path: Path) -> Iterator[Engine]:
    """A migrated, isolated SQLite engine."""
    engine = make_engine(tmp_path / "clinic.db")
    run_migrations(engine)
    try:
        yield engine
    finally:
        engine.dispose()
