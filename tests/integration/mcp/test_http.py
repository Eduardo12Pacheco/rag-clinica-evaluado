"""Standalone streamable-HTTP transport, DNS-rebinding protection (S45, T14)."""

from __future__ import annotations

import httpx2
import pytest
from mcp import Client

from clinic_rag.adapters.mcp.server import build_mcp_server
from clinic_rag.application.facade import ClinicRag
from clinic_rag.domain.models import Role
from support.mcp_http import serve_app

pytestmark = pytest.mark.anyio

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "t14-probe", "version": "0.1.0"},
    },
}


async def test_http_transport_lists_tools_and_searches(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.PATIENT)
    app = server.streamable_http_app(host="127.0.0.1")

    with serve_app(app) as port:
        async with Client(f"http://127.0.0.1:{port}/mcp", raise_exceptions=True) as client:
            tools = await client.list_tools()
            result = await client.call_tool(
                "search_clinic_knowledge",
                {"query": "cuánto cuesta la limpieza dental", "k": 3},
            )

    assert {tool.name for tool in tools.tools} == {
        "search_clinic_knowledge",
        "answer_clinic_question",
        "list_documents",
    }
    assert result.is_error is False
    assert result.structured_content["items"][0]["doc_id"] == "servicios-y-precios"  # type: ignore[index]


async def test_http_transport_rejects_a_foreign_host_header(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.PATIENT)
    app = server.streamable_http_app(host="127.0.0.1")

    with serve_app(app) as port:
        async with httpx2.AsyncClient() as http:
            response = await http.post(
                f"http://127.0.0.1:{port}/mcp",
                headers={"Host": "evil.example"},
                json=INITIALIZE,
            )

    assert response.status_code == 421
