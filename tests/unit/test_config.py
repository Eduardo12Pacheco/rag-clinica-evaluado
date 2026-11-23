"""Typed settings contract (D31)."""

from __future__ import annotations

from pathlib import Path

import pytest

from clinic_rag.config import Settings


def test_defaults_match_decision_d31() -> None:
    settings = Settings()

    assert settings.fake is False
    assert settings.chat_provider == "ollama"
    assert settings.chat_model == "qwen2.5:7b-instruct"
    assert settings.embedding_provider == "ollama"
    assert settings.embedding_model == "bge-m3"
    assert settings.ollama_url == "http://127.0.0.1:11434"
    assert settings.judge == "deterministic"
    assert settings.rerank_provider == "none"
    assert settings.chunker == "markdown_600"
    assert settings.analyzer == "fold_stem"
    assert settings.retrieval_mode == "hybrid"
    assert settings.k == 5
    assert settings.fetch_k == 30
    assert settings.rrf_k == 60
    assert settings.context_k == 5
    assert settings.max_retrieval_rounds == 2
    assert settings.max_generation_attempts == 2
    assert settings.max_llm_calls == 14
    assert settings.host == "127.0.0.1"
    assert settings.port == 24000
    assert settings.mcp_port == 24001
    assert settings.synthetic_data is True


def test_environment_uses_clinic_prefix(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CLINIC_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CLINIC_FAKE", "1")
    monkeypatch.setenv("CLINIC_K", "8")
    monkeypatch.setenv("CLINIC_CHAT_PROVIDER", "fake")
    monkeypatch.setenv("CLINIC_ALLOWED_HOSTS", "localhost:*,127.0.0.1:*")

    settings = Settings()

    assert settings.home == tmp_path / "home"
    assert settings.data_dir == tmp_path / "home"
    assert settings.fake is True
    assert settings.k == 8
    assert settings.chat_provider == "fake"
    assert settings.allowed_hosts_list == ["localhost:*", "127.0.0.1:*"]


def test_data_dir_falls_back_to_platform_dir(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CLINIC_HOME", raising=False)

    settings = Settings()

    assert settings.home is None
    assert settings.data_dir.name == "rag-clinica-evaluado"
    assert settings.data_dir.is_absolute()


def test_invalid_port_and_k_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLINIC_PORT", "70000")
    with pytest.raises(ValueError, match="port"):
        Settings()

    monkeypatch.delenv("CLINIC_PORT")
    monkeypatch.setenv("CLINIC_K", "0")
    with pytest.raises(ValueError, match="k"):
        Settings()


def test_effective_db_overrides_lose_to_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CLINIC_K", "7")
    settings = Settings()

    effective = settings.effective({"k": 9, "chunker": "markdown_300"})

    assert effective.k == 7  # environment wins over the DB override
    assert effective.chunker == "markdown_300"
    assert settings.k == 7  # the original object is never mutated
