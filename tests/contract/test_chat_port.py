"""Port contract: every chat adapter speaks validated JSON-in/JSON-out (D12)."""

from __future__ import annotations

import json
from typing import Any

import httpx2
from langchain_core.messages import AIMessage, HumanMessage
from langchain_openai import ChatOpenAI

from clinic_rag.adapters.llm.ollama import OllamaChatModel
from clinic_rag.adapters.llm.openai import OpenAIChatModel
from clinic_rag.adapters.llm.scripted import ScriptedChatModel
from clinic_rag.application.graph.schemas import ClassifyOut
from clinic_rag.application.ports import JsonRequest, JsonResult, LlmTask

PAYLOAD = {"question": "¿A qué hora abren los sábados?"}
ANSWER = '{"domain": "in_domain", "needs_decomposition": false}'
KEY = "s" + "k-" + "test-" + "0123456789abcdef" * 2
BASE = "https://api.openai.test/v1"


def make_request() -> JsonRequest[ClassifyOut]:
    return JsonRequest(
        task=LlmTask.CLASSIFY,
        system="TASK: classify\nReply with one JSON object matching the schema; no prose.",
        user_json=PAYLOAD,
        schema=ClassifyOut,
    )


def assert_chat_contract(result: JsonResult[Any]) -> None:
    """Shared invariants of every structured completion."""
    assert isinstance(result.value, ClassifyOut)
    assert result.value.domain == "in_domain"
    assert isinstance(result.raw, str)
    assert json.loads(result.raw)["domain"] == "in_domain"
    assert result.usage.prompt > 0
    assert result.usage.completion > 0
    assert result.latency_ms >= 0.0


class StubChat:
    def __init__(self, responses: list[Any]) -> None:
        self.responses = responses
        self.calls: list[list[Any]] = []

    def bind(self, **kwargs: Any) -> StubChat:
        del kwargs
        return self

    def invoke(self, messages: list[Any]) -> Any:
        self.calls.append(messages)
        return self.responses.pop(0)


def test_scripted_chat_contract() -> None:
    model = ScriptedChatModel({LlmTask.CLASSIFY: [json.loads(ANSWER)]})
    result = model.complete_json(make_request())
    assert_chat_contract(result)
    assert model.requests[0].user_json == PAYLOAD
    assert model.name


def test_ollama_chat_contract() -> None:
    usage = {"input_tokens": 9, "output_tokens": 4, "total_tokens": 13}
    stub = StubChat([AIMessage(content=ANSWER, usage_metadata=usage)])
    model = OllamaChatModel(model="qwen2.5:7b-instruct", base_url="http://ollama.test", chat=stub)
    result = model.complete_json(make_request())
    assert_chat_contract(result)
    user_message = stub.calls[0][1]
    assert isinstance(user_message, HumanMessage)
    assert json.loads(user_message.content) == PAYLOAD


class MockOpenAI:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(json.loads(request.content))
        return httpx2.Response(
            200,
            json={
                "id": "chatcmpl-contract",
                "object": "chat.completion",
                "created": 1764672000,
                "model": "gpt-4.1-mini",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": ANSWER},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 9, "completion_tokens": 4, "total_tokens": 13},
            },
        )


def test_openai_chat_contract() -> None:
    handler = MockOpenAI()
    chat = ChatOpenAI(
        model="gpt-4.1-mini",
        temperature=0,
        api_key=KEY,
        base_url=BASE,
        timeout=5,
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handler)),
    )
    model = OpenAIChatModel(
        model="gpt-4.1-mini", api_key=KEY, base_url=BASE, timeout_s=5, chat=chat
    )
    result = model.complete_json(make_request())
    assert_chat_contract(result)
    body = handler.requests[0]
    assert json.loads(body["messages"][1]["content"]) == PAYLOAD
    assert body["response_format"]["json_schema"]["name"] == "classify"
