"""MCP client configuration snippets for the Ajustes screen (S46, T19)."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query

from clinic_rag.adapters.api.deps import OperatorDep, Services
from clinic_rag.adapters.mcp.config_snippets import (
    CLIENTS,
    DEFAULT_HTTP_URL,
    ClientName,
    TransportName,
    build_config_snippet,
)
from clinic_rag.domain.models import Role

router = APIRouter(tags=["mcp"])


@router.get("/mcp/snippets")
def mcp_snippets(  # noqa: PLR0913, PLR0917 - one thin adapter over the CLI builder
    services: Services,
    principal: OperatorDep,
    client: Annotated[ClientName, Query()] = "claude-desktop",
    transport: Annotated[TransportName, Query()] = "stdio",
    role: Annotated[Literal["patient", "operator"], Query()] = "patient",
    url: Annotated[str, Query(max_length=500)] = DEFAULT_HTTP_URL,
) -> dict[str, str]:
    """Render the same ready-to-paste snippet as ``clinic-rag mcp config``."""
    del principal
    if client not in CLIENTS:
        raise HTTPException(
            status_code=422,
            detail={
                "error": {
                    "code": "invalid_client",
                    "message": f"Cliente MCP no válido. Use: {', '.join(CLIENTS)}.",
                }
            },
        )
    try:
        snippet = build_config_snippet(
            client=client,
            transport=transport,
            role=Role(role),
            home=services.data_dir,
            url=url,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail={"error": {"code": "invalid_transport", "message": str(exc)}},
        ) from exc
    return {
        "client": client,
        "transport": transport,
        "role": role,
        "snippet": snippet,
        "clients": ",".join(CLIENTS),
    }


__all__ = ["router"]
