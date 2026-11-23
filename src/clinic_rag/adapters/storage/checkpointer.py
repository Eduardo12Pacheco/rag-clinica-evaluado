"""LangGraph SQLite checkpointer (D13).

One conversation is persisted as redacted rows in ``conversation_turns``; the
checkpointer stores per-run graph state under ``thread_id = run_id`` so traces
can be reconstructed after a restart without cross-run state bleed.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver


def create_checkpointer(home: Path) -> SqliteSaver:
    """Create and initialise the SQLite checkpointer under ``home``."""
    home.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(home / "checkpoints.sqlite"), check_same_thread=False)
    saver = SqliteSaver(connection)
    saver.setup()
    return saver
