"""Run trace storage (D22, S30)."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import Engine, RowMapping

from clinic_rag.adapters.storage.tables import TraceRow
from clinic_rag.application.ports import TraceFilters, TraceRecord, TraceStorePort
from clinic_rag.domain.models import Role


def _trace_from(row: RowMapping) -> TraceRecord:
    return TraceRecord(
        id=str(row["id"]),
        ts=str(row["ts"]),
        run_id=str(row["run_id"]),
        role=Role(str(row["role"])),
        channel=str(row["channel"]),
        question_redacted=str(row["question_redacted"]),
        status=str(row["status"]),
        duration_ms=float(row["duration_ms"]),
        prompt_tokens=int(row["prompt_tokens"]),
        completion_tokens=int(row["completion_tokens"]),
        data=dict(row["data"] or {}),
    )


class SqlTraceStore(TraceStorePort):
    """SQLAlchemy implementation of ``TraceStorePort``."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def save(self, trace: TraceRecord) -> None:
        values = {
            "id": trace.id,
            "ts": trace.ts,
            "run_id": trace.run_id,
            "role": trace.role.value,
            "channel": trace.channel,
            "question_redacted": trace.question_redacted,
            "status": trace.status,
            "duration_ms": trace.duration_ms,
            "prompt_tokens": trace.prompt_tokens,
            "completion_tokens": trace.completion_tokens,
            "data": trace.data,
        }
        statement = sqlite_insert(TraceRow).values(**values)
        statement = statement.on_conflict_do_update(
            index_elements=[TraceRow.id],
            set_={key: value for key, value in values.items() if key != "id"},
        )
        with self._engine.begin() as conn:
            conn.execute(statement)

    def get(self, trace_id: str) -> TraceRecord | None:
        with self._engine.connect() as conn:
            row = (
                conn.execute(select(TraceRow).where(TraceRow.id == trace_id))
                .mappings()
                .one_or_none()
            )
        return _trace_from(row) if row is not None else None

    def list(self, filters: TraceFilters | None = None) -> list[TraceRecord]:
        filters = filters or TraceFilters()
        statement = select(TraceRow).order_by(TraceRow.ts.desc(), TraceRow.id.desc())
        if filters.status is not None:
            statement = statement.where(TraceRow.status == filters.status)
        if filters.role is not None:
            statement = statement.where(TraceRow.role == filters.role.value)
        if filters.channel is not None:
            statement = statement.where(TraceRow.channel == filters.channel)
        statement = statement.offset(filters.offset).limit(filters.limit)
        with self._engine.connect() as conn:
            rows = conn.execute(statement).mappings()
            return [_trace_from(row) for row in rows]

    def count(self) -> int:
        with self._engine.connect() as conn:
            return int(conn.execute(select(func.count()).select_from(TraceRow)).scalar_one())


__all__ = ["SqlTraceStore"]
