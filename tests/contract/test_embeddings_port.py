"""Port contract: every embeddings adapter behaves like ``EmbeddingsPort`` (D11)."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence

import httpx
import pytest
import respx

from clinic_rag.adapters.embeddings.fake import FakeEmbeddings
from clinic_rag.adapters.embeddings.ollama import OllamaEmbeddings
from clinic_rag.adapters.embeddings.openai import OpenAIEmbeddings

OLLAMA_BASE = "http://ollama.test:11434"
OPENAI_BASE = "https://api.openai.test/v1"


def assert_embedding_contract(
    adapter: FakeEmbeddings | OllamaEmbeddings | OpenAIEmbeddings,
    texts: Sequence[str],
) -> None:
    """Shared invariants: empty input, unit vectors, dimensions, query parity."""
    profile = adapter.profile
    assert profile.provider in {"fake", "ollama", "openai"}
    assert profile.model
    assert profile.dim > 0

    assert adapter.embed_documents([]) == []
    vectors = adapter.embed_documents(texts)
    profile = adapter.profile
    assert len(vectors) == len(texts)
    assert all(len(vector) == profile.dim for vector in vectors)
    assert all(len(vector) == len(vectors[0]) for vector in vectors)
    for vector in vectors:
        assert all(isinstance(component, float) for component in vector)
        assert math.sqrt(sum(component * component for component in vector)) == pytest.approx(1.0)

    query = adapter.embed_query(texts[0])
    assert len(query) == profile.dim
    assert math.sqrt(sum(component * component for component in query)) == pytest.approx(1.0)


def test_fake_embeddings_contract() -> None:
    assert_embedding_contract(FakeEmbeddings(), ["limpieza dental", "horario sábado"])


@respx.mock
def test_ollama_embeddings_contract() -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        return httpx.Response(200, json={"embeddings": [[1.0, 0.0, 0.0, 0.0]] * len(body["input"])})

    respx.post(f"{OLLAMA_BASE}/api/embed").mock(side_effect=reply)
    adapter = OllamaEmbeddings(base_url=OLLAMA_BASE, model="bge-m3", timeout_s=5)
    try:
        assert_embedding_contract(adapter, ["limpieza dental", "horario sábado"])
    finally:
        adapter.close()


@respx.mock
def test_openai_embeddings_contract() -> None:
    def reply(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": index, "embedding": [1.0, 0.0, 0.0, 0.0]}
                    for index, _ in enumerate(body["input"])
                ]
            },
        )

    respx.post(f"{OPENAI_BASE}/embeddings").mock(side_effect=reply)
    adapter = OpenAIEmbeddings(
        base_url=OPENAI_BASE,
        api_key="s" + "k-" + "test-" + "0123456789abcdef" * 2,
        timeout_s=5,
    )
    try:
        assert_embedding_contract(adapter, ["limpieza dental", "horario sábado"])
    finally:
        adapter.close()
