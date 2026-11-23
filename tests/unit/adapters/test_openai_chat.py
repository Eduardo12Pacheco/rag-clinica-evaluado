"""OpenAI chat adapter (D12): bound json_schema, repair, no key leakage."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import httpx2
import pytest
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_openai import ChatOpenAI

from clinic_rag.adapters.llm.openai import OpenAIChatModel
from clinic_rag.application.graph.schemas import ClassifyOut
from clinic_rag.application.ports import JsonRequest, LlmTask
from clinic_rag.domain.errors import ConfigError, LlmProtocolError, ModelUnavailable

BASE = "https://api.openai.test/v1"
KEY = "s" + "k-" + "test-" + "0123456789abcdef" * 2
FIXTURES = Path(__file__).parents[2] / "fixtures" / "openai"


def fixture(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def request(task: LlmTask = LlmTask.CLASSIFY) -> JsonRequest[ClassifyOut]:
    return JsonRequest(
        task=task,
        system="TASK: classify\nReply with one JSON object matching the schema; no prose.",
        user_json={"question": "¿A qué hora abren?"},
        schema=ClassifyOut,
    )


class MockOpenAI:
    """``httpx2.MockTransport`` handler: records requests and replays payloads.

    The pinned ``openai`` 3.x SDK speaks ``httpx2``, which ``respx`` (httpx-only)
    cannot intercept; a real ``ChatOpenAI`` with an ``httpx2`` mock transport
    proves the actual request body and parsing without touching the network.
    """

    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.requests: list[dict[str, Any]] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(json.loads(request.content))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def chat_for(handler: MockOpenAI) -> ChatOpenAI:
    return ChatOpenAI(
        model="gpt-4.1-mini",
        temperature=0,
        api_key=KEY,
        base_url=BASE,
        timeout=5,
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )


def make_model(handler: MockOpenAI) -> OpenAIChatModel:
    return OpenAIChatModel(
        model="gpt-4.1-mini", api_key=KEY, base_url=BASE, timeout_s=5, chat=chat_for(handler)
    )


def test_request_uses_json_schema_and_returns_typed_value() -> None:
    handler = MockOpenAI([httpx2.Response(200, json=fixture("chat_json_ok.json"))])
    model = make_model(handler)
    result = model.complete_json(request())

    assert isinstance(result.value, ClassifyOut)
    assert result.value.domain == "in_domain"
    assert result.usage.prompt == 42
    assert result.usage.completion == 9
    body = handler.requests[0]
    assert body["model"] == "gpt-4.1-mini"
    assert body["temperature"] == 0
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["name"] == "classify"
    assert body["response_format"]["json_schema"]["strict"] is False
    assert "properties" in body["response_format"]["json_schema"]["schema"]
    assert model.name == "openai/gpt-4.1-mini"


def test_one_repair_retry_feeds_the_error_back() -> None:
    responses = fixture("chat_invalid_then_ok.json")
    handler = MockOpenAI([httpx2.Response(200, json=item) for item in responses])
    result = make_model(handler).complete_json(request())

    assert result.value.domain == "out_of_domain"
    assert len(handler.requests) == 2
    second_body = handler.requests[1]
    assert len(second_body["messages"]) == 3
    error_payload = json.loads(second_body["messages"][-1]["content"])
    assert "error" in error_payload
    assert result.usage.prompt == 22
    assert result.usage.completion == 6


def test_two_invalid_answers_raise_protocol_error() -> None:
    responses = fixture("chat_invalid_then_ok.json")
    handler = MockOpenAI(
        [httpx2.Response(200, json=responses[0]), httpx2.Response(200, json=responses[0])]
    )
    with pytest.raises(LlmProtocolError):
        make_model(handler).complete_json(request())


def test_http_error_becomes_model_unavailable_without_the_key() -> None:
    handler = MockOpenAI([httpx2.Response(401, json={"error": {"message": "bad key"}})])
    with pytest.raises(ModelUnavailable) as excinfo:
        make_model(handler).complete_json(request())
    assert "401" in str(excinfo.value)
    assert KEY not in str(excinfo.value)


def test_transport_error_becomes_model_unavailable() -> None:
    handler = MockOpenAI([httpx2.ConnectError("refused")])
    with pytest.raises(ModelUnavailable) as excinfo:
        make_model(handler).complete_json(request())
    assert KEY not in str(excinfo.value)


def test_key_is_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    handler = MockOpenAI([httpx2.Response(200, json=fixture("chat_json_ok.json"))])
    make_model(handler).complete_json(request())
    assert KEY not in caplog.text


def test_empty_key_raises_config_error() -> None:
    with pytest.raises(ConfigError):
        OpenAIChatModel(model="gpt-4.1-mini", api_key="  ", base_url=BASE)


class FallbackChat:
    """Rejects the bound ``response_format`` route, accepts ``model_kwargs``."""

    def __init__(self) -> None:
        self.calls: list[list[BaseMessage]] = []
        self.bind_calls: list[dict[str, Any]] = []

    def bind(self, **kwargs: Any) -> FallbackChat:
        self.bind_calls.append(kwargs)
        if "response_format" in kwargs:
            raise TypeError("response_format is not accepted here")
        return self

    def invoke(self, messages: list[BaseMessage]) -> Any:
        self.calls.append(messages)
        return AIMessage(content='{"domain": "in_domain"}')


def test_model_kwargs_fallback_is_used_and_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING)
    chat = FallbackChat()
    model = OpenAIChatModel(
        model="gpt-4.1-mini", api_key=KEY, base_url=BASE, timeout_s=5, chat=chat
    )
    result = model.complete_json(request())
    assert result.value.domain == "in_domain"
    assert len(chat.bind_calls) == 2
    assert "response_format" in chat.bind_calls[0]
    assert "response_format" in chat.bind_calls[1]["model_kwargs"]
    assert any(isinstance(message, HumanMessage) for message in chat.calls[0])
    assert "fallback" in caplog.text
