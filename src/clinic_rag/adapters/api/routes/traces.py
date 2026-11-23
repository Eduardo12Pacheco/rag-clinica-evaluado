"""Read-only trace list and detail endpoints (S30, T15)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, status

from clinic_rag.adapters.api.deps import OperatorDep, Services
from clinic_rag.application.ports import TraceFilters
from clinic_rag.domain.models import Role

router = APIRouter(prefix="/traces", tags=["traces"])


def _trace_payload(trace: Any) -> dict[str, Any]:
    return {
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


@router.get("")
def list_traces(  # noqa: PLR0913, PLR0917 - query filters
    services: Services,
    principal: OperatorDep,
    trace_status: str | None = Query(default=None, alias="status"),
    role: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """List agent run traces with their node timelines."""
    del principal
    filters = TraceFilters(
        status=trace_status,
        role=Role(role) if role else None,
        limit=limit,
        offset=offset,
    )
    items = services.container.traces.list(filters)
    return {
        "items": [_trace_payload(item) for item in items],
        "total": services.container.traces.count(),
    }


@router.get("/{trace_id}")
def get_trace(trace_id: str, services: Services, principal: OperatorDep) -> dict[str, Any]:
    """Return one trace with its redacted JSON detail."""
    del principal
    trace = services.container.traces.get(trace_id)
    if trace is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Traza no encontrada."}},
        )
    return _trace_payload(trace)


__all__ = ["router"]
