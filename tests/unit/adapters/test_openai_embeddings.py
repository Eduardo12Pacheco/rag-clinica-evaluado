"""OpenAI embeddings adapter (D11): exact body, bearer header, no key leakage."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import httpx
import pytest
import respx

from clinic_rag.adapters.embeddings.openai import OpenAIEmbeddings
from clinic_rag.domain.errors import ConfigError, EmbeddingUnavailable
from clinic_rag.domain.redact import redact

BASE = "https://api.openai.test/v1"
URL = f"{BASE}/embeddings"
KEY = "s" + "k-" + "test-" + "0123456789abcdef" * 2
FIXTURE = Path(__file__).parents[2] / "fixtures" / "openai" / "embeddings_ok.json"


def make_adapter(**kwargs: object) -> OpenAIEmbeddings:
    return OpenAIEmbeddings(base_url=BASE, api_key=KEY, timeout_s=5, **kwargs)  # type: ignore[arg-type]


def fixture_payload() -> dict[str, object]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


@respx.mock
def test_request_body_and_authorization_header() -> None:
    route = respx.post(URL).mock(return_value=httpx.Response(200, json=fixture_payload()))
    adapter = make_adapter()
    vectors = adapter.embed_documents(["limpieza dental", "horario"])

    body = json.loads(route.calls[0].request.content)
    assert body == {
        "model": "text-embedding-3-small",
        "input": ["limpieza dental", "horario"],
        "encoding_format": "float",
    }
    assert route.calls[0].request.headers["Authorization"] == f"Bearer {KEY}"
    assert vectors == [[0.6, 0.8, 0.0], [0.0, 0.0, 1.0]]
    assert adapter.profile.provider == "openai"
    assert adapter.profile.id == "openai-text-embedding-3-small-3"


def test_default_profile_is_1536_dimensions() -> None:
    adapter = make_adapter()
    assert adapter.profile.dim == 1536
    adapter.close()


@respx.mock
def test_vectors_are_sorted_by_index() -> None:
    payload = fixture_payload()
    data = payload["data"]
    assert isinstance(data, list)
    payload["data"] = list(reversed(data))
    respx.post(URL).mock(return_value=httpx.Response(200, json=payload))
    adapter = make_adapter()
    assert adapter.embed_documents(["uno", "dos"]) == [[0.6, 0.8, 0.0], [0.0, 0.0, 1.0]]


@respx.mock
def test_key_is_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    respx.post(URL).mock(return_value=httpx.Response(200, json=fixture_payload()))
    adapter = make_adapter()
    adapter.embed_documents(["texto secreto", "otro"])
    assert KEY not in caplog.text
    assert KEY not in redact(f"Authorization: Bearer {KEY}")


@respx.mock
def test_auth_error_is_not_retried_and_does_not_echo_the_key() -> None:
    route = respx.post(URL).mock(return_value=httpx.Response(401, json={"error": "bad key"}))
    adapter = make_adapter()
    with pytest.raises(EmbeddingUnavailable) as excinfo:
        adapter.embed_documents(["uno"])
    assert route.call_count == 1
    assert KEY not in str(excinfo.value)
    assert "401" in str(excinfo.value)


@respx.mock
def test_connect_error_retries_and_hides_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr("clinic_rag.adapters.embeddings._http.time.sleep", sleeps.append)
    route = respx.post(URL).mock(side_effect=httpx.ConnectError("refused"))
    adapter = make_adapter()
    with pytest.raises(EmbeddingUnavailable) as excinfo:
        adapter.embed_documents(["uno"])
    assert route.call_count == 3
    assert sleeps == [0.5, 1.5]
    assert KEY not in str(excinfo.value)


@respx.mock
def test_embedding_count_mismatch_raises() -> None:
    respx.post(URL).mock(return_value=httpx.Response(200, json=fixture_payload()))
    adapter = make_adapter()
    with pytest.raises(EmbeddingUnavailable):
        adapter.embed_documents(["solo uno"])


def test_constructor_rejects_an_empty_key() -> None:
    with pytest.raises(ConfigError):
        OpenAIEmbeddings(base_url=BASE, api_key="   ")


@respx.mock
def test_empty_input_never_calls_the_server() -> None:
    route = respx.post(URL)
    adapter = make_adapter()
    assert adapter.embed_documents([]) == []
    assert route.call_count == 0
