"""SQLAlchemy engine, PRAGMAs, sqlite-vec loading and programmatic Alembic (D6, D21).

The engine is created once per process by the composition root. Every pooled
connection gets the same PRAGMAs (WAL, foreign keys, busy timeout, synchronous
NORMAL) and loads the ``vec0`` extension when the interpreter supports
loadable SQLite extensions. When it does not, ``engine.info["vec_available"]``
is ``False`` and the brute-force vector adapter takes over without crashing.
"""

from __future__ import annotations

import contextlib
import logging
import sqlite3
from pathlib import Path
from typing import Any, cast

import sqlite_vec
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine, event
from sqlalchemy.engine import Engine

from clinic_rag.adapters.storage.checkpointer import create_checkpointer

logger = logging.getLogger(__name__)

_PRIVATE_DIR_MODE = 0o700

_MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def load_vec(conn: sqlite3.Connection) -> None:
    """Load the ``vec0`` SQLite extension on one connection (D6)."""
    conn.enable_load_extension(True)
    try:
        conn.load_extension(str(Path(sqlite_vec.__file__).parent / "vec0"))
    finally:
        conn.enable_load_extension(False)


def _info(engine: Engine) -> dict[str, Any]:
    """Return the per-engine information dict attached by ``make_engine``."""
    return cast(dict[str, Any], getattr(engine, "info", {}))


def _configure_connection(engine: Engine, dbapi_connection: sqlite3.Connection) -> None:
    info = _info(engine)
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA synchronous=NORMAL")
    finally:
        cursor.close()

    try:
        load_vec(dbapi_connection)
    except (AttributeError, sqlite3.OperationalError) as exc:
        if info.get("vec_available", False):
            logger.warning("sqlite-vec unavailable on this interpreter: %s", exc)
        info["vec_available"] = False
        info["vec_error"] = str(exc)
    else:
        info["vec_available"] = True


def make_engine(db_path: str | Path) -> Engine:
    """Create a SQLite engine with WAL, foreign keys and sqlite-vec loaded."""
    path = Path(db_path)
    if not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.parent.stat().st_mode & 0o777 != _PRIVATE_DIR_MODE and path.parent.name:
            with contextlib.suppress(OSError):  # pragma: no cover - exotic filesystems
                path.parent.chmod(_PRIVATE_DIR_MODE)

    engine = create_engine(
        URL.create("sqlite+pysqlite", database=str(path)),
        connect_args={"check_same_thread": False},
    )
    setattr(engine, "info", {"vec_available": False})  # noqa: B010 - SQLAlchemy 2.1 dropped Engine.info
    event.listen(engine, "connect", lambda conn, record: _configure_connection(engine, conn))

    # Trigger the connect event once so the backend is known before use.
    with engine.connect():
        pass
    return engine


def run_migrations(engine: Engine) -> None:
    """Upgrade the database to Alembic head (idempotent)."""
    config = Config()
    config.set_main_option("script_location", str(_MIGRATIONS_DIR))
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


__all__ = [
    "create_checkpointer",
    "load_vec",
    "make_engine",
    "run_migrations",
]
