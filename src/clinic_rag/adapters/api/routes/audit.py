"""Hash-chained audit endpoints: list, verify, export (S53, T15)."""

from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, Query
from fastapi.responses import Response

from clinic_rag.adapters.api.deps import AdminDep, OperatorDep, Services
from clinic_rag.application.ports import AuditFilters

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
def list_audit(  # noqa: PLR0913, PLR0917 - query filters
    services: Services,
    principal: OperatorDep,
    actor: str | None = Query(default=None),
    event: str | None = Query(default=None),
    since: str | None = Query(default=None),
    until: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """List audit events plus the current chain status."""
    del principal
    filters = AuditFilters(
        actor=actor, event=event, since=since, until=until, limit=limit, offset=offset
    )
    items = services.container.audit.list(filters)
    chain = services.container.audit.verify()
    return {
        "items": [item.model_dump(mode="json") for item in items],
        "total": services.container.audit.count(),
        "chain": chain.model_dump(mode="json"),
    }


@router.get("/verify")
def verify_audit(services: Services, principal: AdminDep) -> dict[str, Any]:
    """Recompute the whole hash chain and report the first bad row."""
    del principal
    return services.container.audit.verify().model_dump(mode="json")


@router.get("/export.csv")
def export_audit(services: Services, principal: AdminDep) -> Response:
    """Export the audit log as CSV (admin only)."""
    del principal
    events = services.container.audit.list(AuditFilters(limit=200, offset=0))
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["seq", "ts", "actor", "event", "subject", "hash"])
    for event in events:
        writer.writerow([event.seq, event.ts, event.actor, event.event, event.subject, event.hash])
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="audit.csv"'},
    )


__all__ = ["router"]
