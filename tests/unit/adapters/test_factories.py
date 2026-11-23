"""Adapter factories: provider selection, key requirements, fake override (D11/D12)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from clinic_rag.adapters.embeddings.factory import build_embeddings
from clinic_rag.adapters.embeddings.fake import FakeEmbeddings
from clinic_rag.adapters.embeddings.ollama import OllamaEmbeddings
from clinic_rag.adapters.embeddings.openai import OpenAIEmbeddings
from clinic_rag.adapters.llm.factory import (
    _load_chat_openai_class,
    build_chat,
    build_fake_chat,
)
from clinic_rag.adapters.llm.ollama import OllamaChatModel
from clinic_rag.adapters.llm.openai import OpenAIChatModel
from clinic_rag.adapters.llm.scripted import ScriptedChatModel
from clinic_rag.application.graph.schemas import ClassifyOut
from clinic_rag.application.ports import JsonRequest, LlmTask
from clinic_rag.config import Settings
from clinic_rag.domain.errors import ConfigError


@pytest.fixture(autouse=True)
def _clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


def test_fake_embeddings_are_selected_by_the_fake_flag(tmp_home: Path) -> None:
    settings = Settings(home=tmp_home, fake=True, embedding_provider="openai")
    assert isinstance(build_embeddings(settings), FakeEmbeddings)


def test_fake_embeddings_are_selected_by_provider(tmp_home: Path) -> None:
    settings = Settings(home=tmp_home, embedding_provider="fake")
    assert isinstance(build_embeddings(settings), FakeEmbeddings)


def test_ollama_embeddings_are_the_default(tmp_home: Path) -> None:
    adapter = build_embeddings(Settings(home=tmp_home))
    assert isinstance(adapter, OllamaEmbeddings)
    assert adapter.profile.model == "bge-m3"
    adapter.close()


def test_openai_embeddings_require_a_key(tmp_home: Path) -> None:
    settings = Settings(home=tmp_home, embedding_provider="openai")
    with pytest.raises(ConfigError, match="OPENAI_API_KEY"):
        build_embeddings(settings)


def test_openai_embeddings_use_the_environment_key(
    tmp_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-0123456789abcdef0123456789abcdef")
    adapter = build_embeddings(Settings(home=tmp_home, embedding_provider="openai"))
    assert isinstance(adapter, OpenAIEmbeddings)
    assert "sk-test" not in repr(adapter)
    adapter.close()


def test_fake_chat_is_selected_by_the_fake_flag_even_for_openai(tmp_home: Path) -> None:
    adapter = build_chat(Settings(home=tmp_home, fake=True, chat_provider="openai"))
    assert isinstance(adapter, ScriptedChatModel)
    result = adapter.complete_json(
        JsonRequest(
            task=LlmTask.CLASSIFY,
            system="TASK: classify",
            user_json={"question": "¿A qué hora abren?"},
            schema=ClassifyOut,
        )
    )
    assert result.value.domain == "in_domain"


def test_fake_chat_builder_is_stable_across_calls() -> None:
    first = build_fake_chat()
    second = build_fake_chat()
    assert first is not second
    assert first.name == "scripted"


def test_ollama_chat_is_the_default(tmp_home: Path) -> None:
    adapter = build_chat(Settings(home=tmp_home))
    assert isinstance(adapter, OllamaChatModel)
    assert adapter.name == "ollama/qwen2.5:7b-instruct"


def test_openai_chat_requires_a_key(tmp_home: Path) -> None:
    settings = Settings(home=tmp_home, chat_provider="openai")
    with pytest.raises(ConfigError, match="OPENAI_API_KEY"):
        build_chat(settings)


def test_openai_chat_uses_the_environment_key(
    tmp_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-0123456789abcdef0123456789abcdef")
    adapter = build_chat(Settings(home=tmp_home, chat_provider="openai"))
    assert isinstance(adapter, OpenAIChatModel)
    assert adapter.name == "openai/gpt-4.1-mini"


def test_missing_openai_extra_raises_a_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "langchain_openai", None)
    with pytest.raises(ConfigError, match=r"\[openai\]"):
        _load_chat_openai_class()


def test_factory_return_types_implement_the_protocols(tmp_home: Path) -> None:
    embeddings = build_embeddings(Settings(home=tmp_home, fake=True))
    chat = build_chat(Settings(home=tmp_home, fake=True))
    assert isinstance(chat, ScriptedChatModel)
    assert callable(embeddings.embed_documents)
