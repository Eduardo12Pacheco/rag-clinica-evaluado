"""Query, query streaming and retrieval-only endpoints (S44, T15)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from clinic_rag.adapters.api.deps import PrincipalDep, Services
from clinic_rag.adapters.api.schemas import (
    QueryRequest,
    SearchRequest,
    build_filters,
    build_options,
    mode_or_default,
)
from clinic_rag.adapters.api.sse import HEARTBEAT_SECONDS, SSE_MEDIA_TYPE, comment, frame
from clinic_rag.domain.models import Role

router = APIRouter(tags=["query"])


@router.post("/query")
def query(body: QueryRequest, services: Services, principal: PrincipalDep) -> dict[str, Any]:
    """Answer one question through the agentic graph using the caller's role."""
    role = principal.retrieval_role(body.role)
    answer = services.container.runner.run(
        body.question,
        role=role,
        options=build_options(body.options),
        conversation_id=body.conversation_id,
        channel="api",
    )
    return answer.to_public_dict()


@router.post("/query/stream")
def query_stream(
    body: QueryRequest, services: Services, principal: PrincipalDep
) -> StreamingResponse:
    """Stream the typed graph events of one question as SSE frames."""
    role = principal.retrieval_role(body.role)

    def event_source() -> Iterator[str]:
        yield comment("stream open")
        try:
            for event in services.container.runner.stream(
                body.question,
                role=role,
                options=build_options(body.options),
                conversation_id=body.conversation_id,
                channel="api",
            ):
                yield frame(event.type, event.data)
        except GeneratorExit:  # client disconnected: stop before persisting a partial run
            return

    return StreamingResponse(
        event_source(),
        media_type=SSE_MEDIA_TYPE,
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "X-Heartbeat-Seconds": str(int(HEARTBEAT_SECONDS)),
        },
    )


@router.post("/search")
def search(body: SearchRequest, services: Services, principal: PrincipalDep) -> dict[str, Any]:
    """Return the role-filtered chunks with their full score breakdown."""
    role = principal.retrieval_role(body.role)
    result = services.container.retrieval.search(
        body.query,
        role=Role(role),
        k=body.k,
        mode=mode_or_default(body.mode),
        rerank=body.rerank,
        filters=build_filters(body.filters),
    )
    return {
        "items": [item.model_dump(mode="json") for item in result.items],
        "timings_ms": {"retrieval": round(result.latency_ms, 3)},
        "mode": result.mode.value,
        "role": result.role.value,
        "candidate_count": result.candidate_count,
    }


__all__ = ["router"]
