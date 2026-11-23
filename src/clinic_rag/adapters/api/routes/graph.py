"""Compiled graph Mermaid endpoint (S31, T15)."""

from __future__ import annotations

from fastapi import APIRouter

from clinic_rag.adapters.api.deps import PrincipalDep, Services

router = APIRouter(tags=["graph"])


@router.get("/graph/mermaid")
def graph_mermaid(services: Services, principal: PrincipalDep) -> dict[str, str]:
    """Return the compiled LangGraph as Mermaid (any authenticated caller)."""
    del principal
    graph = services.container.runner.graph.get_graph()
    return {"mermaid": graph.draw_mermaid()}


__all__ = ["router"]
