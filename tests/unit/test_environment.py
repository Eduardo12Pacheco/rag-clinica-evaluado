"""Portable environment blocks attached to measured reports (T20, D30)."""

from __future__ import annotations

from pathlib import Path

from clinic_rag.adapters.observability.environment import collect_environment
from clinic_rag.application.environment import EnvironmentInfo
from clinic_rag.config import Settings


def test_fake_profile_does_not_probe_ollama(tmp_path: Path) -> None:
    info = collect_environment(
        Settings(home=tmp_path, fake=True), profile="fake", judge="deterministic"
    )

    assert isinstance(info, EnvironmentInfo)
    assert info.profile == "fake"
    assert info.ollama_version is None
    assert info.ollama_url is None
    assert info.model_digests == {}
    assert info.python
    assert info.cpu
    assert info.created_at


def test_real_environment_serializes_the_reproducibility_fields(tmp_path: Path) -> None:
    info = collect_environment(
        Settings(home=tmp_path),
        profile="real",
        judge="llm",
        probe_ollama=False,
        reranker="onnx",
    )

    payload = info.model_dump(mode="json")

    assert payload["profile"] == "real"
    assert payload["judge"] == "llm"
    assert payload["reranker"] == "onnx"
    assert "OS" in payload["os"] or payload["os"]
