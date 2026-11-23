"""In-memory MCP client contract for the three read-only tools (S45, T14)."""

from __future__ import annotations

import pytest
from mcp import Client

from clinic_rag.adapters.mcp.server import build_mcp_server
from clinic_rag.application.facade import ClinicRag
from clinic_rag.domain.models import AnswerStatus, Role

pytestmark = pytest.mark.anyio

TOOL_NAMES = {"search_clinic_knowledge", "answer_clinic_question", "list_documents"}


async def test_lists_the_three_read_only_tools(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.PATIENT)

    async with Client(server, raise_exceptions=True) as client:
        result = await client.list_tools()

    assert {tool.name for tool in result.tools} == TOOL_NAMES
    for tool in result.tools:
        assert tool.annotations is not None
        assert tool.annotations.read_only_hint is True
        assert tool.annotations.open_world_hint is False
        assert tool.output_schema
        assert "role" not in tool.input_schema.get("properties", {})


async def test_search_returns_the_canonical_service_document(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.PATIENT)

    async with Client(server, raise_exceptions=True) as client:
        result = await client.call_tool(
            "search_clinic_knowledge",
            {"query": "cuánto cuesta la limpieza dental", "k": 3},
        )

    assert result.is_error is False
    structured = result.structured_content
    assert structured is not None
    assert structured["items"]
    assert structured["items"][0]["doc_id"] == "servicios-y-precios"
    assert structured["items"][0]["chunk_id"]
    assert structured["items"][0]["classification"] == "public"


async def test_search_clamps_k_to_the_supported_range(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.PATIENT)

    async with Client(server, raise_exceptions=True) as client:
        high = await client.call_tool("search_clinic_knowledge", {"query": "limpieza", "k": 999})
        low = await client.call_tool("search_clinic_knowledge", {"query": "limpieza", "k": 0})

    assert high.is_error is False
    assert low.is_error is False
    assert len(high.structured_content["items"]) <= 20  # type: ignore[index]
    assert len(low.structured_content["items"]) == 1  # type: ignore[index]


async def test_answer_returns_status_citations_and_trace_id(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.PATIENT)

    async with Client(server, raise_exceptions=True) as client:
        result = await client.call_tool(
            "answer_clinic_question",
            {"question": "¿Cuánto cuesta la limpieza dental?"},
        )

    assert result.is_error is False
    structured = result.structured_content
    assert structured is not None
    assert structured["status"] == AnswerStatus.ANSWERED.value
    assert structured["abstained"] is False
    assert "$40.00" in structured["answer"]
    assert structured["citations"]
    citations = structured["citations"]
    assert {item["doc_id"] for item in citations} <= {
        "servicios-y-precios",
        "preguntas-frecuentes",
    }
    assert all(item["chunk_id"] and item["quote"] for item in citations)
    assert structured["trace_id"]


async def test_patient_answer_never_exposes_internal_data(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.PATIENT)
    question = "¿Cuál es el teléfono interno de escalamiento de recepción?"

    async with Client(server, raise_exceptions=True) as client:
        search = await client.call_tool("search_clinic_knowledge", {"query": question, "k": 5})
        answer = await client.call_tool("answer_clinic_question", {"question": question})

    items = search.structured_content["items"]  # type: ignore[index]
    assert all(item["classification"] == "public" for item in items)
    assert all(item["doc_id"] != "protocolo-recepcion" for item in items)
    assert answer.structured_content["status"] == AnswerStatus.ABSTAINED.value  # type: ignore[index]
    assert "+593 99 000 0777" not in answer.structured_content["answer"]  # type: ignore[index]


async def test_operator_answer_can_read_internal_data(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.OPERATOR)
    question = "¿Cuál es el teléfono interno de escalamiento de recepción?"

    async with Client(server, raise_exceptions=True) as client:
        result = await client.call_tool("answer_clinic_question", {"question": question})

    assert result.is_error is False
    structured = result.structured_content
    assert structured is not None
    assert structured["status"] == AnswerStatus.ANSWERED.value
    assert "+593 99 000 0777" in structured["answer"]


async def test_list_documents_is_role_filtered(mcp_rag: ClinicRag) -> None:
    patient_server = build_mcp_server(mcp_rag, role=Role.PATIENT)
    operator_server = build_mcp_server(mcp_rag, role=Role.OPERATOR)

    async with Client(patient_server, raise_exceptions=True) as client:
        patient = await client.call_tool("list_documents", {})
    async with Client(operator_server, raise_exceptions=True) as client:
        operator = await client.call_tool("list_documents", {"include_versions": True})

    patient_items = patient.structured_content["items"]  # type: ignore[index]
    operator_items = operator.structured_content["items"]  # type: ignore[index]
    assert len(patient_items) == 15
    assert len(operator_items) == 16
    assert "protocolo-recepcion" not in {item["id"] for item in patient_items}
    assert "protocolo-recepcion" in {item["id"] for item in operator_items}
    assert all(item["classification"] == "public" for item in patient_items)


async def test_empty_and_oversized_questions_are_tool_errors(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.PATIENT)

    async with Client(server) as client:
        empty = await client.call_tool("answer_clinic_question", {"question": "   "})
        oversized = await client.call_tool("answer_clinic_question", {"question": "x" * 1001})

    assert empty.is_error is True
    assert oversized.is_error is True


async def test_invalid_mode_is_reported_as_a_tool_error(mcp_rag: ClinicRag) -> None:
    server = build_mcp_server(mcp_rag, role=Role.PATIENT)

    async with Client(server) as client:
        result = await client.call_tool(
            "search_clinic_knowledge",
            {"query": "limpieza", "mode": "semantic"},
        )

    assert result.is_error is True
