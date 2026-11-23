"""Shared structured-JSON completion loop for LangChain chat adapters (D12).

Every call sends one JSON document as the user message, binds the task schema,
validates the answer and performs at most one repair retry with the validation
error fed back as a second user JSON. The context travels only as JSON strings,
so retrieved text can never become model instructions.
"""

from __future__ import annotations

import json
import math
import time
from abc import ABC, abstractmethod
from typing import Any

import httpx
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from clinic_rag.adapters.llm.json_utils import extract_json
from clinic_rag.application.ports import JsonRequest, JsonResult, LlmTask
from clinic_rag.domain.errors import LlmProtocolError, ModelUnavailable
from clinic_rag.domain.models import TokenUsage

MAX_ATTEMPTS = 2


def estimate_tokens(text: str) -> int:
    """Cheap deterministic token estimate used when the provider omits usage."""
    return max(1, math.ceil(len(text) / 4))


def message_text(message: Any) -> str:
    """Return text content from a LangChain message (str or content blocks)."""
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return str(content)


def usage_from_message(message: Any) -> TokenUsage:
    """Read token usage from ``usage_metadata`` or ``response_metadata``."""
    metadata = getattr(message, "usage_metadata", None)
    if isinstance(metadata, dict):
        return TokenUsage(
            prompt=int(metadata.get("input_tokens") or 0),
            completion=int(metadata.get("output_tokens") or 0),
        )
    response_metadata = getattr(message, "response_metadata", None)
    if isinstance(response_metadata, dict):
        token_usage = response_metadata.get("token_usage")
        if isinstance(token_usage, dict):
            return TokenUsage(
                prompt=int(token_usage.get("prompt_tokens") or 0),
                completion=int(token_usage.get("completion_tokens") or 0),
            )
    return TokenUsage()


class StructuredChatModel(ABC):
    """Template method shared by the Ollama and OpenAI chat adapters."""

    def __init__(self, *, name: str, transport_hint: str = "") -> None:
        self._name = name
        self._transport_hint = transport_hint

    @property
    def name(self) -> str:
        """Human-readable model name used in traces."""
        return self._name

    @abstractmethod
    def _invoke(self, messages: list[BaseMessage], schema: type[BaseModel], task: LlmTask) -> Any:
        """Run one provider call and return an ``AIMessage``-like object."""

    def complete_json[T: BaseModel](self, request: JsonRequest[T]) -> JsonResult[T]:
        """Run one structured task with a single repair retry."""
        user_text = json.dumps(request.user_json, ensure_ascii=False)
        messages: list[BaseMessage] = [SystemMessage(request.system), HumanMessage(user_text)]
        usage = TokenUsage()
        raw = ""
        started = time.perf_counter()
        last_error: Exception | None = None
        for attempt in range(MAX_ATTEMPTS):
            try:
                message = self._invoke(messages, request.schema, request.task)
            except (httpx.TransportError, ConnectionError, TimeoutError, OSError) as exc:
                detail = f" {self._transport_hint}" if self._transport_hint else ""
                raise ModelUnavailable(
                    f"{self._name} is unreachable: {type(exc).__name__}.{detail}"
                ) from exc
            raw = message_text(message)
            received = usage_from_message(message)
            usage = TokenUsage(
                prompt=usage.prompt + received.prompt,
                completion=usage.completion + received.completion,
            )
            try:
                value = request.schema.model_validate_json(extract_json(raw))
            except (ValueError, ValidationError) as exc:
                last_error = exc
                if attempt == MAX_ATTEMPTS - 1:
                    break
                messages = [
                    SystemMessage(request.system),
                    HumanMessage(user_text),
                    HumanMessage(json.dumps({"error": str(exc)}, ensure_ascii=False)),
                ]
                continue
            latency_ms = (time.perf_counter() - started) * 1000.0
            if usage.total == 0:
                usage = TokenUsage(
                    prompt=estimate_tokens(f"{request.system}\n{user_text}"),
                    completion=estimate_tokens(raw),
                )
            return JsonResult(value=value, usage=usage, latency_ms=latency_ms, raw=raw)
        raise LlmProtocolError(
            f"{self._name} did not return valid JSON for task {request.task.value!r} "
            f"matching {request.schema.__name__}: {last_error}"
        )
