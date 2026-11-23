"""Run traces persisted locally for the Trazas screen (D22, S30)."""

from __future__ import annotations

from typing import Any

from clinic_rag.application.ports import (
    ClockPort,
    TraceRecord,
    TraceStorePort,
)
from clinic_rag.domain.models import Answer, Role
from clinic_rag.domain.redact import redact
from clinic_rag.domain.time import iso_timestamp


class TraceRecorder:
    """Build and store the trace row of one graph run (implements ``TraceSink``)."""

    def __init__(self, store: TraceStorePort, *, clock: ClockPort) -> None:
        self._store = store
        self._clock = clock

    def record(  # noqa: PLR0913 - one trace row has seven fields
        self,
        *,
        run_id: str,
        role: Role,
        channel: str,
        question: str,
        answer: Answer,
        trace: list[dict[str, Any]],
        llm_log: list[dict[str, Any]],
    ) -> TraceRecord:
        """Persist the node timeline, LLM calls and retrieval/guard stats."""
        retrieval = [
            item.get("summary", {}) for item in trace if item.get("node") == "retrieve_one"
        ]
        record = TraceRecord(
            id=run_id,
            ts=iso_timestamp(self._clock.now()),
            run_id=run_id,
            role=role,
            channel=channel,
            question_redacted=redact(question),
            status=answer.status.value,
            duration_ms=answer.latency_ms,
            prompt_tokens=answer.usage.prompt,
            completion_tokens=answer.usage.completion,
            data={
                "nodes": trace,
                "llm_calls": llm_log,
                "retrieval": {"calls": retrieval},
                "guard": answer.guard.model_dump(mode="json"),
                "prompt_version": answer.prompt_version,
            },
        )
        self._store.save(record)
        return record


__all__ = ["TraceRecorder"]
