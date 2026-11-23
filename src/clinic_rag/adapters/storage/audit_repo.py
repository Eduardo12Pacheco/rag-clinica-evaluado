"""Hash-chained, append-only audit log (D22, S53).

Appends run inside ``BEGIN IMMEDIATE`` so concurrent writers get a serialised
sequence number and see the previous hash. ``UPDATE``/``DELETE`` are rejected by
database triggers; verification recomputes every hash and reports the first bad
sequence number.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.engine import Engine, RowMapping

from clinic_rag.adapters.storage.clock import SystemClock, iso_timestamp
from clinic_rag.adapters.storage.tables import AuditEventRow
from clinic_rag.application.ports import AuditEvent, AuditFilters, AuditLogPort, ClockPort
from clinic_rag.domain.audit import GENESIS_HASH, canonical_json, chain_hash, verify_chain
from clinic_rag.domain.models import ChainStatus


def _row_to_event(row: RowMapping) -> AuditEvent:
    return AuditEvent(
        seq=int(row["seq"]),
        ts=str(row["ts"]),
        actor=str(row["actor"]),
        event=str(row["event"]),
        subject=str(row["subject"]) if row["subject"] is not None else None,
        data=dict(row["data"] or {}),
        prev_hash=str(row["prev_hash"]),
        hash=str(row["hash"]),
    )


def _row_to_mapping(row: RowMapping) -> dict[str, Any]:
    return {
        "seq": int(row["seq"]),
        "ts": str(row["ts"]),
        "actor": str(row["actor"]),
        "event": str(row["event"]),
        "subject": row["subject"],
        "data": dict(row["data"] or {}),
        "prev_hash": str(row["prev_hash"]),
        "hash": str(row["hash"]),
    }


class SqlAuditLog(AuditLogPort):
    """SQLite implementation of the append-only audit chain."""

    def __init__(self, engine: Engine, *, clock: ClockPort | None = None) -> None:
        self._engine = engine
        self._clock = clock or SystemClock()

    def append(
        self,
        actor: str,
        event: str,
        subject: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> AuditEvent:
        payload_data = dict(data or {})
        canonical_json(payload_data)  # fail before touching the database on bad values
        ts = iso_timestamp(self._clock.now())
        raw = self._engine.raw_connection()
        dbapi: Any = raw.driver_connection
        if dbapi is None:  # pragma: no cover - sqlite always exposes a DBAPI connection
            raise RuntimeError("raw connection is unavailable")
        try:
            dbapi.execute("BEGIN IMMEDIATE")
            last = dbapi.execute(
                "SELECT seq, hash FROM audit_events ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            seq = int(last[0]) + 1 if last is not None else 1
            prev_hash = str(last[1]) if last is not None else GENESIS_HASH
            payload: dict[str, Any] = {
                "seq": seq,
                "ts": ts,
                "actor": actor,
                "event": event,
                "subject": subject,
                "data": payload_data,
                "prev_hash": prev_hash,
            }
            row_hash = chain_hash(prev_hash, payload)
            dbapi.execute(
                "INSERT INTO audit_events(seq, ts, actor, event, subject, data, prev_hash, hash) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    seq,
                    ts,
                    actor,
                    event,
                    subject,
                    canonical_json(payload_data),
                    prev_hash,
                    row_hash,
                ),
            )
            dbapi.commit()
        except Exception:
            dbapi.rollback()
            raise
        finally:
            raw.close()
        return AuditEvent(
            seq=seq,
            ts=ts,
            actor=actor,
            event=event,
            subject=subject,
            data=payload_data,
            prev_hash=prev_hash,
            hash=row_hash,
        )

    def list(self, filters: AuditFilters | None = None) -> list[AuditEvent]:
        filters = filters or AuditFilters()
        statement = select(AuditEventRow).order_by(AuditEventRow.seq)
        if filters.actor is not None:
            statement = statement.where(AuditEventRow.actor == filters.actor)
        if filters.event is not None:
            statement = statement.where(AuditEventRow.event == filters.event)
        if filters.since is not None:
            statement = statement.where(AuditEventRow.ts >= filters.since)
        if filters.until is not None:
            statement = statement.where(AuditEventRow.ts <= filters.until)
        statement = statement.offset(filters.offset).limit(filters.limit)
        with self._engine.connect() as conn:
            rows = conn.execute(statement).mappings()
            return [_row_to_event(row) for row in rows]

    def count(self) -> int:
        with self._engine.connect() as conn:
            return int(conn.execute(select(func.count()).select_from(AuditEventRow)).scalar_one())

    def verify(self) -> ChainStatus:
        with self._engine.connect() as conn:
            rows = conn.execute(select(AuditEventRow).order_by(AuditEventRow.seq)).mappings()
            mappings = [_row_to_mapping(row) for row in rows]
        return verify_chain(mappings)


__all__ = ["SqlAuditLog"]
