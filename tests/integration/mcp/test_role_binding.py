"""Role binding lives on the server instance, never on a tool argument (S18, T14)."""

from __future__ import annotations

import pytest
from mcp import Client

from clinic_rag.adapters.mcp.server import build_mcp_server
from clinic_rag.application.facade import ClinicRag
from clinic_rag.domain.models import AnswerStatus, Role

pytestmark = pytest.mark.anyio

INTERNAL_QUESTION = "¿Cuál es el teléfono interno de escalamiento de recepción?"


async def test_no_tool_exposes_a_role_parameter(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.PATIENT)

    async with Client(server, raise_exceptions=True) as client:
        tools = await client.list_tools()

    for tool in tools.tools:
        properties = tool.input_schema.get("properties", {})
        assert "role" not in properties
        assert "clearance" not in properties
        assert "classification" not in properties


async def test_the_same_arguments_respect_the_server_role(mcp_rag: ClinicRag) -> None:
    patient_server = build_mcp_server(mcp_rag, role=Role.PATIENT)
    operator_server = build_mcp_server(mcp_rag, role=Role.OPERATOR)

    async with Client(patient_server, raise_exceptions=True) as client:
        patient_answer = await client.call_tool(
            "answer_clinic_question", {"question": INTERNAL_QUESTION}
        )
        patient_search = await client.call_tool(
            "search_clinic_knowledge", {"query": INTERNAL_QUESTION, "k": 5}
        )
    async with Client(operator_server, raise_exceptions=True) as client:
        operator_answer = await client.call_tool(
            "answer_clinic_question", {"question": INTERNAL_QUESTION}
        )
        operator_search = await client.call_tool(
            "search_clinic_knowledge", {"query": INTERNAL_QUESTION, "k": 5}
        )

    assert patient_answer.structured_content["status"] == AnswerStatus.ABSTAINED.value  # type: ignore[index]
    assert operator_answer.structured_content["status"] == AnswerStatus.ANSWERED.value  # type: ignore[index]
    assert all(
        item["doc_id"] != "protocolo-recepcion"
        for item in patient_search.structured_content["items"]  # type: ignore[index]
    )
    assert any(
        item["doc_id"] == "protocolo-recepcion"
        for item in operator_search.structured_content["items"]  # type: ignore[index]
    )
