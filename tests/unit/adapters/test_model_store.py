"""Checksummed reranker model store (D18, S15)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import httpx
import pytest

from clinic_rag.adapters.rerank.model_store import RERANKER_REVISION, HfModelStore
from clinic_rag.domain.errors import ChecksumMismatch, ModelUnavailable

TOKENIZER_BYTES = b'{"tokenizer": "tiny"}'
MODEL_BYTES = b"tiny-onnx-model"
TOKENIZER_PATH = "tokenizer.json"
MODEL_PATH = "onnx/model_quint8_avx2.onnx"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _transport(requests: list[httpx.Request]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith(TOKENIZER_PATH):
            return httpx.Response(200, content=TOKENIZER_BYTES)
        if request.url.path.endswith(MODEL_PATH):
            return httpx.Response(200, content=MODEL_BYTES)
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def _store(home: Path, requests: list[httpx.Request], *, pins: dict[str, str] | None = None):
    return HfModelStore(
        home,
        variant="avx2",
        transport=_transport(requests),
        pins=pins
        if pins is not None
        else {
            TOKENIZER_PATH: _sha256(TOKENIZER_BYTES),
            MODEL_PATH: _sha256(MODEL_BYTES),
        },
    )


def test_pull_downloads_verifies_and_reports_status(tmp_path: Path) -> None:
    requests: list[httpx.Request] = []
    store = _store(tmp_path, requests)
    progress: list[tuple[int, int]] = []

    files = store.pull(lambda done, total: progress.append((done, total)))

    assert files.tokenizer.read_bytes() == TOKENIZER_BYTES
    assert files.model.read_bytes() == MODEL_BYTES
    assert not list((tmp_path / "models" / "reranker").glob("*.part"))
    assert progress
    assert progress[-1][0] == progress[-1][1] == len(TOKENIZER_BYTES) + len(MODEL_BYTES)
    assert len(requests) == 2
    assert all(RERANKER_REVISION in str(request.url) for request in requests)
    assert requests[0].url.path.endswith(TOKENIZER_PATH)

    status = store.status()
    assert status.downloaded is True
    assert status.available is True
    assert status.bytes == len(TOKENIZER_BYTES) + len(MODEL_BYTES)
    assert status.variant == "avx2"


def test_pull_reuses_already_verified_files(tmp_path: Path) -> None:
    requests: list[httpx.Request] = []
    store = _store(tmp_path, requests)
    store.pull()
    requests.clear()

    store.pull()

    assert requests == []


def test_tampered_download_is_deleted_and_rejected(tmp_path: Path) -> None:
    requests: list[httpx.Request] = []
    store = _store(
        tmp_path,
        requests,
        pins={TOKENIZER_PATH: "0" * 64, MODEL_PATH: _sha256(MODEL_BYTES)},
    )

    with pytest.raises(ChecksumMismatch):
        store.pull()

    reranker_dir = tmp_path / "models" / "reranker"
    assert not (reranker_dir / TOKENIZER_PATH).exists()
    assert not list(reranker_dir.glob("*.part"))
    assert store.status().downloaded is False


def test_status_before_download_and_auto_variant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("clinic_rag.adapters.rerank.model_store.platform.machine", lambda: "arm64")
    store = HfModelStore(tmp_path, variant="auto")

    status = store.status()

    assert status.downloaded is False
    assert status.bytes == 0
    assert store.paths().model.name == "model_qint8_arm64.onnx"


def test_http_error_is_reported_without_leaving_partial_files(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(503, content=b"unavailable")

    store = HfModelStore(
        tmp_path,
        variant="avx2",
        transport=httpx.MockTransport(handler),
        pins={TOKENIZER_PATH: _sha256(TOKENIZER_BYTES), MODEL_PATH: _sha256(MODEL_BYTES)},
    )

    with pytest.raises(ModelUnavailable):
        store.pull()

    reranker_dir = tmp_path / "models" / "reranker"
    assert not list(reranker_dir.glob("*.part"))
    assert store.status().downloaded is False
