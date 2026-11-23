"""Ollama embeddings adapter (D11): exact request, batching, retries, errors."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from clinic_rag.adapters.embeddings.ollama import OllamaEmbeddings
from clinic_rag.domain.errors import EmbeddingUnavailable

BASE = "http://ollama.test:11434"
URL = f"{BASE}/api/embed"


def make_adapter(**kwargs: object) -> OllamaEmbeddings:
    return OllamaEmbeddings(base_url=BASE, model="bge-m3", timeout_s=5, **kwargs)  # type: ignore[arg-type]


def response_for(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)
    return httpx.Response(
        200,
        json={"embeddings": [[1.0, 0.0] for _ in body["input"]]},
    )


@respx.mock
def test_request_body_is_exact_and_vectors_are_normalised(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("clinic_rag.adapters.embeddings._http.time.sleep", sleeps.append)
    route = respx.post(URL).mock(
        return_value=httpx.Response(200, json={"embeddings": [[3.0, 4.0], [0.0, 2.0]]})
    )
    adapter = make_adapter()
    vectors = adapter.embed_documents(["uno", "dos"])

    assert route.call_count == 1
    body = json.loads(route.calls[0].request.content)
    assert body == {
        "model": "bge-m3",
        "input": ["uno", "dos"],
        "truncate": True,
        "keep_alive": "30m",
    }
    assert vectors == [[0.6, 0.8], [0.0, 1.0]]
    assert adapter.profile.dim == 2
    assert adapter.profile.id == "ollama-bge-m3-2"
    assert sleeps == []


@respx.mock
def test_batches_of_sixteen() -> None:
    route = respx.post(URL).mock(side_effect=response_for)
    adapter = make_adapter()
    adapter.embed_documents([f"texto {index}" for index in range(17)])

    assert route.call_count == 2
    first = json.loads(route.calls[0].request.content)
    second = json.loads(route.calls[1].request.content)
    assert len(first["input"]) == 16
    assert len(second["input"]) == 1


@respx.mock
def test_empty_input_never_calls_the_server() -> None:
    route = respx.post(URL)
    adapter = make_adapter()
    assert adapter.embed_documents([]) == []
    assert route.call_count == 0


@respx.mock
def test_query_uses_the_same_endpoint() -> None:
    route = respx.post(URL).mock(return_value=httpx.Response(200, json={"embeddings": [[1, 0]]}))
    adapter = make_adapter()
    assert adapter.embed_query("limpieza") == [1.0, 0.0]
    assert json.loads(route.calls[0].request.content)["input"] == ["limpieza"]


@respx.mock
def test_server_error_is_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("clinic_rag.adapters.embeddings._http.time.sleep", sleeps.append)
    route = respx.post(URL).mock(return_value=httpx.Response(500, text="boom"))
    adapter = make_adapter()
    with pytest.raises(EmbeddingUnavailable):
        adapter.embed_documents(["uno"])
    assert route.call_count == 1
    assert sleeps == []


@respx.mock
def test_client_error_is_not_retried() -> None:
    route = respx.post(URL).mock(return_value=httpx.Response(404, text="missing"))
    adapter = make_adapter()
    with pytest.raises(EmbeddingUnavailable):
        adapter.embed_documents(["uno"])
    assert route.call_count == 1


@respx.mock
def test_connect_error_retries_twice_then_reports_the_docker_commands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("clinic_rag.adapters.embeddings._http.time.sleep", sleeps.append)
    route = respx.post(URL).mock(side_effect=httpx.ConnectError("refused"))
    adapter = make_adapter()
    with pytest.raises(EmbeddingUnavailable) as excinfo:
        adapter.embed_documents(["uno"])
    assert route.call_count == 3
    assert sleeps == [0.5, 1.5]
    assert "docker start ollama-agentes" in str(excinfo.value)
    assert "ollama pull bge-m3" in str(excinfo.value)


@respx.mock
def test_connect_error_then_success_recovers(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("clinic_rag.adapters.embeddings._http.time.sleep", sleeps.append)
    route = respx.post(URL).mock(
        side_effect=[
            httpx.ConnectError("refused"),
            httpx.Response(200, json={"embeddings": [[2, 0]]}),
        ]
    )
    adapter = make_adapter()
    assert adapter.embed_documents(["uno"]) == [[1.0, 0.0]]
    assert route.call_count == 2
    assert sleeps == [0.5]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"embeddings": []},
        {"embeddings": [[1.0, 0.0]]},
        {"embeddings": [[], []]},
        {"embeddings": [[1.0, 0.0], [1.0]]},
        {"embeddings": "nope"},
    ],
)
@respx.mock
def test_malformed_responses_raise(payload: dict[str, object]) -> None:
    respx.post(URL).mock(return_value=httpx.Response(200, json=payload))
    adapter = make_adapter()
    with pytest.raises(EmbeddingUnavailable):
        adapter.embed_documents(["uno", "dos"])


@respx.mock
def test_non_finite_vectors_raise() -> None:
    payload = json.dumps({"embeddings": [[float("nan"), 0.0]]})
    respx.post(URL).mock(return_value=httpx.Response(200, text=payload))
    adapter = make_adapter()
    with pytest.raises(EmbeddingUnavailable):
        adapter.embed_documents(["uno"])


def test_profile_uses_bge_m3_default_dimension_before_the_first_call() -> None:
    adapter = make_adapter()
    assert adapter.profile.dim == 1024
    assert adapter.profile.id == "ollama-bge-m3-1024"
    adapter.close()
