"""Trace repository (D22, S30)."""

from __future__ import annotations

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError

from clinic_rag.adapters.storage.trace_repo import SqlTraceStore
from clinic_rag.application.ports import TraceFilters, TraceRecord
from clinic_rag.domain.models import Role


def _trace(trace_id: str, *, status: str = "answered", role: Role = Role.PATIENT) -> TraceRecord:
    return TraceRecord(
        id=trace_id,
        ts=f"2026-12-01T14:00:0{trace_id[-1]}.000Z",
        run_id=f"run-{trace_id}",
        role=role,
        channel="sdk",
        question_redacted="¿Cuál es el horario?",
        status=status,
        duration_ms=12.5,
        prompt_tokens=10,
        completion_tokens=20,
        data={"nodes": [{"name": "intake"}], "llm_calls": []},
    )


def test_save_get_and_replace(storage_engine: Engine) -> None:
    store = SqlTraceStore(storage_engine)

    store.save(_trace("t1"))
    assert store.get("t1") == _trace("t1")

    updated = _trace("t1").model_copy(update={"status": "abstained", "duration_ms": 99.0})
    store.save(updated)
    loaded = store.get("t1")
    assert loaded is not None
    assert loaded.status == "abstained"
    assert loaded.duration_ms == 99.0
    assert store.get("missing") is None


def test_list_is_newest_first_and_filtered(storage_engine: Engine) -> None:
    store = SqlTraceStore(storage_engine)
    store.save(_trace("t1"))
    store.save(_trace("t2", status="abstained"))
    store.save(_trace("t3", role=Role.OPERATOR))

    assert [trace.id for trace in store.list()] == ["t3", "t2", "t1"]
    assert [trace.id for trace in store.list(TraceFilters(status="abstained"))] == ["t2"]
    assert [trace.id for trace in store.list(TraceFilters(role=Role.OPERATOR))] == ["t3"]
    assert [trace.id for trace in store.list(TraceFilters(limit=1, offset=1))] == ["t2"]
    assert store.count() == 3


def test_trace_data_round_trips(storage_engine: Engine) -> None:
    store = SqlTraceStore(storage_engine)
    trace = _trace("t1").model_copy(
        update={"data": {"nodes": [], "retrieval": {"mode": "hybrid", "k": 5}}}
    )

    store.save(trace)

    assert store.get("t1").data["retrieval"] == {"mode": "hybrid", "k": 5}  # type: ignore[union-attr]


def test_unknown_trace_returns_none(storage_engine: Engine) -> None:
    assert SqlTraceStore(storage_engine).get("nope") is None


def test_save_requires_migrated_schema(storage_engine: Engine) -> None:
    with storage_engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE traces")

    with pytest.raises(OperationalError):
        SqlTraceStore(storage_engine).save(_trace("t1"))
