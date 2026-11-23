"""Ollama chat adapter (D12): schema binding, JSON repair, transport errors."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
import respx
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from ollama import ResponseError

from clinic_rag.adapters.llm.ollama import OllamaChatModel
from clinic_rag.application.graph.schemas import ClassifyOut
from clinic_rag.application.ports import JsonRequest, LlmTask
from clinic_rag.domain.errors import LlmProtocolError, ModelUnavailable

BASE = "http://ollama.test:11434"


class StubChat:
    """Minimal stand-in for ``ChatOllama`` (bind returns self, invoke replays)."""

    def __init__(self, responses: list[Any]) -> None:
        self.responses = responses
        self.bind_kwargs: list[dict[str, Any]] = []
        self.calls: list[list[Any]] = []

    def bind(self, **kwargs: Any) -> StubChat:
        self.bind_kwargs.append(kwargs)
        return self

    def invoke(self, messages: list[Any]) -> Any:
        self.calls.append(messages)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def message(content: str, *, prompt: int = 11, completion: int = 7) -> AIMessage:
    return AIMessage(
        content=content,
        usage_metadata={"input_tokens": prompt, "output_tokens": completion, "total_tokens": 18},
    )


def request(task: LlmTask = LlmTask.CLASSIFY) -> JsonRequest[ClassifyOut]:
    return JsonRequest(
        task=task,
        system="TASK: classify\nReply with one JSON object matching the schema; no prose.",
        user_json={"question": "¿A qué hora abren?"},
        schema=ClassifyOut,
    )


def make_model(stub: StubChat) -> OllamaChatModel:
    return OllamaChatModel(model="qwen2.5:7b-instruct", base_url=BASE, chat=stub)


def test_valid_json_returns_a_typed_result_and_binds_the_schema() -> None:
    stub = StubChat([message('{"domain": "in_domain", "needs_decomposition": false}')])
    model = make_model(stub)
    result = model.complete_json(request())

    assert isinstance(result.value, ClassifyOut)
    assert result.value.domain == "in_domain"
    assert stub.bind_kwargs == [{"format": ClassifyOut.model_json_schema()}]
    sent = stub.calls[0]
    assert isinstance(sent[0], SystemMessage)
    assert isinstance(sent[1], HumanMessage)
    assert json.loads(sent[1].content) == {"question": "¿A qué hora abren?"}
    assert result.usage.prompt == 11
    assert result.usage.completion == 7


def test_fenced_json_is_accepted() -> None:
    stub = StubChat([message('```json\n{"domain": "out_of_domain"}\n```')])
    result = make_model(stub).complete_json(request())
    assert result.value.domain == "out_of_domain"


def test_one_repair_retry_appends_the_validation_error() -> None:
    stub = StubChat([message("esto no es json"), message('{"domain": "in_domain"}')])
    result = make_model(stub).complete_json(request())

    assert result.value.domain == "in_domain"
    assert len(stub.calls) == 2
    second = stub.calls[1]
    assert isinstance(second[-1], HumanMessage)
    error_payload = json.loads(second[-1].content)
    assert "error" in error_payload
    assert result.usage.prompt == 22
    assert result.usage.completion == 14


def test_two_invalid_answers_raise_protocol_error() -> None:
    stub = StubChat([message("nope"), message('{"domain": "not_a_domain"}')])
    with pytest.raises(LlmProtocolError):
        make_model(stub).complete_json(request())
    assert len(stub.calls) == 2


def test_transport_error_becomes_model_unavailable() -> None:
    stub = StubChat([httpx.ConnectError("refused")])
    with pytest.raises(ModelUnavailable) as excinfo:
        make_model(stub).complete_json(request())
    assert "docker start ollama-agentes" in str(excinfo.value)


def test_ollama_response_error_becomes_model_unavailable() -> None:
    stub = StubChat([ResponseError("model not found")])
    with pytest.raises(ModelUnavailable) as excinfo:
        make_model(stub).complete_json(request())
    assert "qwen2.5:7b-instruct" in str(excinfo.value)


def test_default_constructor_pins_the_decided_sampling_parameters() -> None:
    model = OllamaChatModel(model="qwen2.5:7b-instruct", base_url=BASE)
    chat = model._chat
    assert chat.model == "qwen2.5:7b-instruct"
    assert chat.temperature == 0
    assert chat.seed == 42
    assert chat.num_ctx == 8192
    assert chat.num_predict == 768
    assert chat.keep_alive == "30m"
    assert model.name == "ollama/qwen2.5:7b-instruct"


@respx.mock
def test_list_models_reads_api_tags() -> None:
    respx.get(f"{BASE}/api/tags").mock(
        return_value=httpx.Response(
            200,
            json={"models": [{"name": "qwen2.5:7b-instruct"}, {"name": "bge-m3:latest"}]},
        )
    )
    model = OllamaChatModel(model="qwen2.5:7b-instruct", base_url=BASE)
    assert model.list_models() == ["qwen2.5:7b-instruct", "bge-m3:latest"]
    model.close()


@respx.mock
def test_list_models_errors_become_model_unavailable() -> None:
    respx.get(f"{BASE}/api/tags").mock(side_effect=httpx.ConnectError("refused"))
    model = OllamaChatModel(model="qwen2.5:7b-instruct", base_url=BASE)
    with pytest.raises(ModelUnavailable) as excinfo:
        model.list_models()
    assert "docker start ollama-agentes" in str(excinfo.value)
    model.close()
