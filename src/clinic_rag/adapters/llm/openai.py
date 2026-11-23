"""OpenAI chat adapter over ``langchain_openai.ChatOpenAI`` (D12).

The structured call binds a strict ``json_schema`` response format so the model
returns one JSON object. If the installed LangChain version rejects the bound
route, the adapter falls back to ``model_kwargs`` and logs a warning (never the
key). The API key is handed to ``ChatOpenAI`` only.
"""

from __future__ import annotations

import logging
from typing import Any

import openai
from langchain_core.messages import BaseMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from clinic_rag.adapters.llm._structured import StructuredChatModel
from clinic_rag.application.ports import LlmTask
from clinic_rag.domain.errors import ConfigError, ModelUnavailable

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_S = 120.0
OPENAI_HINT = "Check OPENAI_API_KEY and the configured OpenAI base URL; the key is never logged."
MAX_RETRIES = 0


def _response_format(schema: type[BaseModel], task: LlmTask) -> dict[str, Any]:
    return {
        "type": "json_schema",
        "json_schema": {
            "name": task.value,
            "schema": schema.model_json_schema(),
            "strict": False,
        },
    }


class OpenAIChatModel(StructuredChatModel):
    """OpenAI chat model with JSON-schema-bound structured calls."""

    def __init__(
        self,
        *,
        model: str = "gpt-4.1-mini",
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        timeout_s: float = DEFAULT_TIMEOUT_S,
        chat: Any | None = None,
    ) -> None:
        key = api_key.strip()
        if not key:
            raise ConfigError("The OpenAI API key must not be empty.")
        if any(char in key for char in ("\n", "\r", "\x00")):
            raise ConfigError("The OpenAI API key must be a single line without NUL bytes.")
        super().__init__(name=f"openai/{model}", transport_hint=OPENAI_HINT)
        self._model_name = model
        self._chat = chat or ChatOpenAI(
            model=model,
            temperature=0,
            api_key=key,
            base_url=base_url.rstrip("/"),
            timeout=timeout_s,
            max_retries=MAX_RETRIES,
        )

    def _invoke(self, messages: list[BaseMessage], schema: type[BaseModel], task: LlmTask) -> Any:
        response_format = _response_format(schema, task)
        try:
            bound = self._chat.bind(response_format=response_format)
        except Exception:
            logger.warning(
                "ChatOpenAI rejected the bound response_format; using the model_kwargs fallback."
            )
            bound = self._chat.bind(model_kwargs={"response_format": response_format})
        try:
            return bound.invoke(messages)
        except (openai.APIConnectionError, openai.APITimeoutError) as exc:
            raise ModelUnavailable(
                f"{self._name} is unreachable: {type(exc).__name__}. {OPENAI_HINT}"
            ) from exc
        except openai.APIStatusError as exc:
            raise ModelUnavailable(
                f"{self._name} returned HTTP {exc.status_code}. {OPENAI_HINT}"
            ) from exc
        except openai.APIError as exc:
            raise ModelUnavailable(
                f"{self._name} returned an API error: {type(exc).__name__}. {OPENAI_HINT}"
            ) from exc
