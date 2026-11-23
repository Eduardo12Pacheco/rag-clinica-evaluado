"""Ollama chat adapter over ``langchain_ollama.ChatOllama`` (D12)."""

from __future__ import annotations

from typing import Any

import httpx
from langchain_core.messages import BaseMessage
from langchain_ollama import ChatOllama
from ollama import ResponseError
from pydantic import BaseModel

from clinic_rag.adapters.llm._structured import StructuredChatModel
from clinic_rag.application.ports import LlmTask
from clinic_rag.domain.errors import ModelUnavailable

CONNECT_TIMEOUT_S = 3.0
DEFAULT_TIMEOUT_S = 120.0
HTTP_ERROR_THRESHOLD = 400
MODEL_HINT = (
    "Start the shared container with `docker start ollama-agentes` and pull the model with "
    "`docker exec ollama-agentes ollama pull {model}`."
)


class OllamaChatModel(StructuredChatModel):
    """Local Ollama chat model with JSON-schema-bound structured calls."""

    def __init__(
        self,
        *,
        model: str = "qwen2.5:7b-instruct",
        base_url: str = "http://127.0.0.1:11434",
        timeout_s: float = DEFAULT_TIMEOUT_S,
        connect_timeout_s: float = CONNECT_TIMEOUT_S,
        chat: Any | None = None,
    ) -> None:
        super().__init__(
            name=f"ollama/{model}",
            transport_hint=MODEL_HINT.format(model=model),
        )
        self._model_name = model
        self._base_url = base_url.rstrip("/")
        self._chat = chat or ChatOllama(
            model=model,
            base_url=self._base_url,
            temperature=0,
            seed=42,
            num_ctx=8192,
            num_predict=768,
            keep_alive="30m",
            client_kwargs={"timeout": timeout_s},
        )
        self._probe = httpx.Client(timeout=httpx.Timeout(timeout_s, connect=connect_timeout_s))

    def _invoke(self, messages: list[BaseMessage], schema: type[BaseModel], task: LlmTask) -> Any:
        del task  # Ollama binds the schema itself; the task name is not sent.
        bound = self._chat.bind(format=schema.model_json_schema())
        try:
            return bound.invoke(messages)
        except ResponseError as exc:
            raise ModelUnavailable(
                f"Ollama model {self._model_name!r} is unavailable: {exc}. "
                + MODEL_HINT.format(model=self._model_name)
            ) from exc

    def list_models(self) -> list[str]:
        """Return the model tags installed in the Ollama server (used by ``doctor``)."""
        try:
            response = self._probe.get(f"{self._base_url}/api/tags")
        except httpx.TransportError as exc:
            raise ModelUnavailable(
                f"Ollama is unreachable at {self._base_url}: {type(exc).__name__}. "
                + MODEL_HINT.format(model=self._model_name)
            ) from exc
        if response.status_code >= HTTP_ERROR_THRESHOLD:
            raise ModelUnavailable(
                f"Ollama's /api/tags returned HTTP {response.status_code}. "
                + MODEL_HINT.format(model=self._model_name)
            )
        try:
            payload = response.json()
            models = payload["models"]
            names = [str(item["name"]) for item in models if item.get("name")]
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ModelUnavailable("Ollama's /api/tags returned an invalid body.") from exc
        return names

    def close(self) -> None:
        """Close the probe client (LangChain owns its own HTTP client)."""
        self._probe.close()

    def __enter__(self) -> OllamaChatModel:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
