"""The real serve app exposes role-bound MCP mounts with API keys (T15)."""

from __future__ import annotations

import httpx2
import pytest
from mcp import Client

from support.mcp_http import authed_transport, serve_app

pytestmark = pytest.mark.anyio

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "t15-probe", "version": "0.1.0"},
    },
}


@pytest.fixture
def anyio_backend() -> str:
    """Run every async API test with asyncio (D3)."""
    return "asyncio"


def _keys(api_app) -> tuple[str, str]:
    auth = api_app.state.services.auth
    patient = auth.create_api_key("patient-mcp", "patient").key
    operator = auth.create_api_key("operator-mcp", "operator").key
    return patient, operator


async def test_patient_and_operator_mounts_enforce_key_roles(api_app) -> None:
    patient, operator = _keys(api_app)
    with serve_app(api_app) as port:
        async with Client(
            authed_transport(f"http://127.0.0.1:{port}/mcp/patient", patient),
            raise_exceptions=True,
        ) as client:
            tools = await client.list_tools()
            documents = await client.call_tool("list_documents", {})

        async with Client(
            authed_transport(f"http://127.0.0.1:{port}/mcp/operator/", operator),
            raise_exceptions=True,
        ) as client:
            answer = await client.call_tool(
                "answer_clinic_question",
                {"question": "¿Cuál es el teléfono interno de escalamiento de recepción?"},
            )

        async with httpx2.AsyncClient() as http:
            no_key = await http.post(f"http://127.0.0.1:{port}/mcp/patient/", json=INITIALIZE)
            wrong_role = await http.post(
                f"http://127.0.0.1:{port}/mcp/operator/",
                headers={"Authorization": f"Bearer {patient}"},
                json=INITIALIZE,
            )

    assert {tool.name for tool in tools.tools} == {
        "search_clinic_knowledge",
        "answer_clinic_question",
        "list_documents",
    }
    assert len(documents.structured_content["items"]) == 15  # type: ignore[index]
    assert "+593 99 000 0777" in answer.structured_content["answer"]  # type: ignore[index]
    assert no_key.status_code == 401
    assert wrong_role.status_code == 403
