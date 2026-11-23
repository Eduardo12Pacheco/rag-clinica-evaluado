"""Hash-chained audit repository (D22, S53)."""

from __future__ import annotations

import sqlite3

import pytest
from sqlalchemy.engine import Engine

from clinic_rag.adapters.storage.audit_repo import SqlAuditLog
from clinic_rag.adapters.storage.clock import SystemClock, frozen_clock
from clinic_rag.application.ports import AuditFilters, AuditLogPort
from clinic_rag.domain.audit import GENESIS_HASH, canonical_json, chain_hash


def test_append_links_hashes_and_verifies(storage_engine: Engine) -> None:
    log: AuditLogPort = SqlAuditLog(storage_engine, clock=frozen_clock())

    first = log.append("admin", "auth.login", "user:admin")
    second = log.append("admin", "ingest.document", "doc:d1", {"version": 1})
    third = log.append("system", "query.answered", None, {"role": "patient"})

    assert [first.seq, second.seq, third.seq] == [1, 2, 3]
    assert first.prev_hash == GENESIS_HASH
    assert second.prev_hash == first.hash
    assert third.prev_hash == second.hash
    expected = chain_hash(
        third.prev_hash,
        {
            "seq": third.seq,
            "ts": third.ts,
            "actor": "system",
            "event": "query.answered",
            "subject": None,
            "data": {"role": "patient"},
            "prev_hash": third.prev_hash,
        },
    )
    assert third.hash == expected
    assert third.ts == "2026-12-01T14:00:00.000Z"
    status = log.verify()
    assert status.ok is True
    assert status.events == 3
    assert log.count() == 3


def test_list_filters_and_limits(storage_engine: Engine) -> None:
    log = SqlAuditLog(storage_engine, clock=frozen_clock())
    log.append("admin", "auth.login", "a")
    log.append("system", "ingest.document", "b")
    log.append("admin", "doc.delete", "c")

    assert [event.event for event in log.list(AuditFilters(actor="admin"))] == [
        "auth.login",
        "doc.delete",
    ]
    assert [event.subject for event in log.list(AuditFilters(event="ingest.document"))] == ["b"]
    assert [event.seq for event in log.list(AuditFilters(limit=1, offset=1))] == [2]


def test_verify_detects_tampered_row(storage_engine: Engine) -> None:
    log = SqlAuditLog(storage_engine, clock=frozen_clock())
    for index in range(3):
        log.append("admin", "event", f"subject-{index}", {"index": index})

    raw = sqlite3.connect(storage_engine.url.database)
    try:
        raw.execute("DROP TRIGGER audit_no_update")
        raw.execute(
            "UPDATE audit_events SET data = ? WHERE seq = 2", (canonical_json({"index": 99}),)
        )
        raw.commit()
    finally:
        raw.close()

    status = log.verify()

    assert status.ok is False
    assert status.first_bad_seq == 2
    assert status.events == 3


def test_verify_detects_deleted_row(storage_engine: Engine) -> None:
    log = SqlAuditLog(storage_engine, clock=frozen_clock())
    for index in range(3):
        log.append("admin", "event", f"subject-{index}")

    raw = sqlite3.connect(storage_engine.url.database)
    try:
        raw.execute("DROP TRIGGER audit_no_delete")
        raw.execute("DELETE FROM audit_events WHERE seq = 2")
        raw.commit()
    finally:
        raw.close()

    status = log.verify()

    assert status.ok is False
    assert status.first_bad_seq == 3


def test_append_is_immediate_and_serialised(storage_engine: Engine) -> None:
    log = SqlAuditLog(storage_engine, clock=SystemClock())
    events = [log.append("system", "event", f"s-{index}") for index in range(5)]

    assert [event.seq for event in events] == [1, 2, 3, 4, 5]
    assert log.verify().ok is True


def test_verify_empty_chain_is_ok(storage_engine: Engine) -> None:
    log = SqlAuditLog(storage_engine, clock=frozen_clock())

    assert log.verify().ok is True
    assert log.count() == 0


def test_data_is_stored_as_json(storage_engine: Engine) -> None:
    log = SqlAuditLog(storage_engine, clock=frozen_clock())
    stored = log.append("system", "event", None, {"nested": {"list": [1, 2, 3]}})

    assert log.list()[0].data == {"nested": {"list": [1, 2, 3]}}
    assert stored.data["nested"]["list"] == [1, 2, 3]


def test_append_rejects_unserialisable_data(storage_engine: Engine) -> None:
    log = SqlAuditLog(storage_engine, clock=frozen_clock())

    with pytest.raises(TypeError):
        log.append("system", "event", None, {"bad": object()})

    assert log.count() == 0
