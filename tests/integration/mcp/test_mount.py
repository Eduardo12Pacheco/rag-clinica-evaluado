"""Mounted MCP apps, bearer roles, slash normalisation and lifespan (S45, T14)."""

from __future__ import annotations

from typing import ClassVar

import httpx2
import pytest
from mcp import Client

from clinic_rag.adapters.mcp.mount import build_mcp_mount
from clinic_rag.application.facade import ClinicRag
from clinic_rag.domain.models import Role
from support.mcp_http import (
    authed_transport,
    mount_host,
    mount_host_without_lifespan,
    serve_app,
)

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


class StubVerifier:
    """A tiny in-memory API-key verifier (the real one arrives in T15)."""

    KEYS: ClassVar[dict[str, Role]] = {
        "patient-key": Role.PATIENT,
        "operator-key": Role.OPERATOR,
    }

    def verify(self, bearer: str) -> Role | None:
        return self.KEYS.get(bearer)


async def test_patient_mount_accepts_a_patient_key_and_no_trailing_slash(
    mcp_rag: ClinicRag,
) -> None:
    mount = build_mcp_mount(mcp_rag, StubVerifier())
    host = mount_host(mount)

    with serve_app(host) as port:
        url = f"http://127.0.0.1:{port}/mcp/patient"
        async with Client(authed_transport(url, "patient-key"), raise_exceptions=True) as client:
            tools = await client.list_tools()
            result = await client.call_tool(
                "search_clinic_knowledge", {"query": "limpieza", "k": 2}
            )

    assert {tool.name for tool in tools.tools} == {
        "search_clinic_knowledge",
        "answer_clinic_question",
        "list_documents",
    }
    assert result.is_error is False


async def test_patient_mount_also_accepts_an_operator_key(mcp_rag: ClinicRag) -> None:
    mount = build_mcp_mount(mcp_rag, StubVerifier())
    host = mount_host(mount)

    with serve_app(host) as port:
        url = f"http://127.0.0.1:{port}/mcp/patient/"
        async with Client(authed_transport(url, "operator-key"), raise_exceptions=True) as client:
            result = await client.call_tool("list_documents", {})

    # The patient mount accepts an operator key but keeps its patient role: the
    # key grants access, never a wider retrieval clearance (S18).
    assert len(result.structured_content["items"]) == 15  # type: ignore[index]


async def test_missing_key_returns_401_and_patient_key_on_operator_returns_403(
    mcp_rag: ClinicRag,
) -> None:
    mount = build_mcp_mount(mcp_rag, StubVerifier())
    host = mount_host(mount)

    with serve_app(host) as port:
        async with httpx2.AsyncClient() as http:
            no_key = await http.post(
                f"http://127.0.0.1:{port}/mcp/patient/",
                json=INITIALIZE,
            )
            wrong_role = await http.post(
                f"http://127.0.0.1:{port}/mcp/operator/",
                headers={"Authorization": "Bearer patient-key"},
                json=INITIALIZE,
            )
            bad_key = await http.post(
                f"http://127.0.0.1:{port}/mcp/patient/",
                headers={"Authorization": "Bearer nope"},
                json=INITIALIZE,
            )

    assert no_key.status_code == 401
    assert wrong_role.status_code == 403
    assert bad_key.status_code == 401


async def test_operator_mount_with_operator_key_reads_internal_data(mcp_rag: ClinicRag) -> None:
    mount = build_mcp_mount(mcp_rag, StubVerifier())
    host = mount_host(mount)

    with serve_app(host) as port:
        url = f"http://127.0.0.1:{port}/mcp/operator/"
        async with Client(authed_transport(url, "operator-key"), raise_exceptions=True) as client:
            result = await client.call_tool(
                "answer_clinic_question",
                {"question": "¿Cuál es el teléfono interno de escalamiento de recepción?"},
            )

    assert result.is_error is False
    assert "+593 99 000 0777" in result.structured_content["answer"]  # type: ignore[index]


async def test_missing_host_lifespan_breaks_the_first_request(mcp_rag: ClinicRag) -> None:
    mount = build_mcp_mount(mcp_rag, StubVerifier())
    host = mount_host_without_lifespan(mount)

    with serve_app(host) as port:
        async with httpx2.AsyncClient() as http:
            response = await http.post(
                f"http://127.0.0.1:{port}/mcp/patient/",
                headers={"Authorization": "Bearer patient-key"},
                json=INITIALIZE,
            )

    # The host must enter both session managers; without it the SDK handler fails.
    assert response.status_code == 500
