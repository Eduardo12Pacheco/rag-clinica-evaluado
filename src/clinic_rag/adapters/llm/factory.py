"""Build the configured chat adapter from settings (D12).

The ``fake`` profile uses the deterministic heuristic model (D29), which needs
the retrieval service for IDF weights when it is available; otherwise it falls
back to flat weights so wiring and smoke tests still work.
"""

from __future__ import annotations

from typing import Any

from clinic_rag.adapters.llm.heuristic import (
    DocumentFrequencySource,
    HeuristicChatModel,
    build_heuristic_chat,
)
from clinic_rag.adapters.secrets import get_openai_key
from clinic_rag.application.ports import ChatModelPort
from clinic_rag.config import Settings
from clinic_rag.domain.errors import ConfigError

OPENAI_KEY_HINT = (
    "OpenAI chat requires an API key: set OPENAI_API_KEY or save it in the "
    "clinic data directory (write-only in the UI)."
)
OPENAI_EXTRA_HINT = (
    "OpenAI support requires the optional dependency group: run `uv sync --extra openai` "
    "or install `rag-clinica-evaluado[openai]`."
)


def _load_chat_openai_class() -> type[Any]:
    """Import ``ChatOpenAI`` lazily so the default install never needs the extra."""
    try:
        from langchain_openai import ChatOpenAI  # noqa: PLC0415 - optional dependency
    except ImportError as exc:
        raise ConfigError(OPENAI_EXTRA_HINT) from exc
    return ChatOpenAI


def build_fake_chat(retrieval: DocumentFrequencySource | None = None) -> HeuristicChatModel:
    """Return the deterministic heuristic model for the fake profile."""
    return build_heuristic_chat(retrieval)


def build_chat(
    settings: Settings,
    *,
    retrieval: DocumentFrequencySource | None = None,
) -> ChatModelPort:
    """Return fake, Ollama or OpenAI chat according to the effective settings."""
    provider = "fake" if settings.fake else settings.chat_provider
    if provider == "fake":
        return build_fake_chat(retrieval)
    if provider == "ollama":
        from clinic_rag.adapters.llm.ollama import OllamaChatModel  # noqa: PLC0415

        return OllamaChatModel(
            model=settings.chat_model,
            base_url=settings.ollama_url,
            timeout_s=float(settings.request_timeout_s),
        )
    if provider == "openai":
        api_key = get_openai_key(settings.data_dir)
        if not api_key:
            raise ConfigError(OPENAI_KEY_HINT)
        _load_chat_openai_class()
        from clinic_rag.adapters.llm.openai import OpenAIChatModel  # noqa: PLC0415

        return OpenAIChatModel(
            model=settings.openai_chat_model,
            api_key=api_key,
            base_url=settings.openai_base_url,
            timeout_s=float(settings.request_timeout_s),
        )
    raise ConfigError(f"Unsupported chat provider: {provider!r}")
