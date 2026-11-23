"""Real-model smoke tests (T20, S42): Ollama embeddings/chat and ONNX reranker.

Run explicitly with the model marker and the shared Ollama container:

    flock /tmp/portfolio-gpu.lock uv run pytest -m model tests/model -q

The tests use the product adapters, so a failure here means the real-model path
is broken, not only the deterministic fake profile.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from clinic_rag.adapters.embeddings.factory import build_embeddings
from clinic_rag.adapters.llm.factory import build_chat
from clinic_rag.adapters.rerank.model_store import HfModelStore
from clinic_rag.adapters.rerank.onnx import OnnxCrossEncoder
from clinic_rag.application.graph import prompts
from clinic_rag.application.graph.schemas import ClassifyOut
from clinic_rag.application.ports import JsonRequest, LlmTask
from clinic_rag.config import Settings

pytestmark = pytest.mark.model

OLLAMA_URL = os.environ.get("CLINIC_OLLAMA_URL", "http://127.0.0.1:11500")
MODEL_HOME = os.environ.get("CLINIC_MODEL_HOME")
GOLD_Q009 = "La consulta de valoración cuesta $25.00 y dura 30 minutos."
UNRELATED = "El horario de atención es de lunes a viernes de 08:00 a 19:00."


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        home=Path(MODEL_HOME) if MODEL_HOME else tmp_path,
        fake=False,
        chat_provider="ollama",
        embedding_provider="ollama",
        ollama_url=OLLAMA_URL,
        rerank_provider="onnx",
    )


def test_ollama_embeddings_are_1024_dimensional_and_semantic(tmp_path: Path) -> None:
    embeddings = build_embeddings(_settings(tmp_path))

    query = embeddings.embed_query("limpieza dental")
    profilaxis = embeddings.embed_query("profilaxis dental")
    schedule = embeddings.embed_query("horario del sábado")

    assert embeddings.profile.dim == 1024
    assert len(query) == 1024
    assert _cosine(query, profilaxis) > _cosine(query, schedule)


def test_ollama_chat_returns_a_structured_classification(tmp_path: Path) -> None:
    chat = build_chat(_settings(tmp_path))
    request: JsonRequest[ClassifyOut] = JsonRequest(
        task=LlmTask.CLASSIFY,
        system=prompts.system_prompt(LlmTask.CLASSIFY),
        user_json=prompts.build_classify_payload("¿Cuánto cuesta una limpieza dental?", []),
        schema=ClassifyOut,
    )

    result = chat.complete_json(request)

    assert isinstance(result.value, ClassifyOut)
    assert result.value.domain == "in_domain"
    assert result.usage.total > 0
    assert result.latency_ms >= 0


def test_onnx_reranker_prefers_the_gold_q009_chunk(tmp_path: Path) -> None:
    store = HfModelStore(_settings(tmp_path).data_dir)
    if not store.status().downloaded:
        store.pull()
    reranker = OnnxCrossEncoder.from_paths(store.paths())

    scores = reranker.rerank(
        "¿Cuánto cuesta una consulta de valoración?",
        [GOLD_Q009, UNRELATED],
    )

    assert len(scores) == 2
    assert scores[0] > scores[1]


def _cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=False))
