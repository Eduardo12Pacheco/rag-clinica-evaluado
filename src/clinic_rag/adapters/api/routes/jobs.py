"""Background job status and SSE progress endpoints (T15)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from clinic_rag.adapters.api.deps import OperatorDep, Services
from clinic_rag.adapters.api.sse import SSE_MEDIA_TYPE, comment, frame

router = APIRouter(tags=["jobs"])


def _job_payload(job: Any) -> dict[str, Any]:
    return {
        "id": job.id,
        "kind": job.kind,
        "status": job.status,
        "progress": job.progress,
        "result": job.result,
        "error": job.error,
    }


@router.get("/jobs/{job_id}")
def get_job(job_id: str, services: Services, principal: OperatorDep) -> dict[str, Any]:
    """Return the current state of one background job."""
    del principal
    job = services.jobs.get(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Trabajo no encontrado."}},
        )
    return _job_payload(job)


@router.get("/jobs/{job_id}/events")
def job_events(job_id: str, services: Services, principal: OperatorDep) -> StreamingResponse:
    """Replay and follow one job's event log as SSE."""
    del principal
    job = services.jobs.get(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Trabajo no encontrado."}},
        )

    def source() -> Iterator[str]:
        yield comment("job stream open")
        try:
            for item in job.tail():
                yield frame(str(item["event"]), item["data"])
        except GeneratorExit:
            return

    return StreamingResponse(
        source(),
        media_type=SSE_MEDIA_TYPE,
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


__all__ = ["router"]
