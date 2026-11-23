"""Scripted chat model used by unit tests and graph fixtures (D12)."""

from __future__ import annotations

import pytest

from clinic_rag.adapters.llm.scripted import ScriptedChatModel
from clinic_rag.application.graph.schemas import ClassifyOut, GenerateOut
from clinic_rag.application.ports import JsonRequest, LlmTask
from clinic_rag.domain.errors import LlmProtocolError


def request(task: LlmTask = LlmTask.CLASSIFY, **user_json: object) -> JsonRequest[ClassifyOut]:
    return JsonRequest(
        task=task,
        system="TASK: classify\nReply with one JSON object matching the schema; no prose.",
        user_json=dict(user_json) or {"question": "¿A qué hora abren?"},
        schema=ClassifyOut,
    )


def test_returns_a_validated_typed_result_and_records_the_request() -> None:
    model = ScriptedChatModel(
        {LlmTask.CLASSIFY: [{"domain": "in_domain", "needs_decomposition": False}]}
    )
    result = model.complete_json(request())
    assert isinstance(result.value, ClassifyOut)
    assert result.value.domain == "in_domain"
    assert result.usage.prompt > 0
    assert result.usage.completion > 0
    assert result.latency_ms >= 0
    assert model.requests == [request()]


def test_per_task_sequences_advance_independently() -> None:
    model = ScriptedChatModel(
        {
            LlmTask.CLASSIFY: [{"domain": "in_domain"}, {"domain": "out_of_domain"}],
            LlmTask.GENERATE: [{"answer": "La limpieza cuesta $40.00 [1]."}],
        }
    )
    assert model.complete_json(request()).value.domain == "in_domain"
    assert model.complete_json(request()).value.domain == "out_of_domain"
    generate = JsonRequest(
        task=LlmTask.GENERATE,
        system="TASK: generate",
        user_json={"context": []},
        schema=GenerateOut,
    )
    result = model.complete_json(generate)
    assert isinstance(result.value, GenerateOut)
    assert result.value.answer.startswith("La limpieza")


def test_callables_receive_the_request() -> None:
    def answer(req: JsonRequest[object]) -> dict[str, str]:
        return {"answer": f"question={req.user_json['question']} [1]."}

    model = ScriptedChatModel({LlmTask.GENERATE: [answer]})
    generate = JsonRequest(
        task=LlmTask.GENERATE,
        system="TASK: generate",
        user_json={"question": "¿Cuánto cuesta?"},
        schema=GenerateOut,
    )
    assert "¿Cuánto cuesta?" in model.complete_json(generate).value.answer


def test_exhausted_script_raises() -> None:
    model = ScriptedChatModel({LlmTask.CLASSIFY: [{"domain": "in_domain"}]})
    model.complete_json(request())
    with pytest.raises(LlmProtocolError):
        model.complete_json(request())


def test_missing_task_raises() -> None:
    model = ScriptedChatModel({})
    with pytest.raises(LlmProtocolError):
        model.complete_json(request())


def test_invalid_payload_raises_instead_of_validating() -> None:
    model = ScriptedChatModel({LlmTask.CLASSIFY: [{"domain": "somewhere_else"}]})
    with pytest.raises(LlmProtocolError):
        model.complete_json(request())


def test_name_is_scripted() -> None:
    assert ScriptedChatModel({}).name == "scripted"
