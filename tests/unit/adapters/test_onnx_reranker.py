"""ONNX cross-encoder adapter with injected session and tokenizer (D18)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pytest

from clinic_rag.adapters.rerank.onnx import OnnxCrossEncoder


@dataclass
class _Input:
    name: str


@dataclass
class _Encoding:
    ids: list[int]
    attention_mask: list[int]


class StubTokenizer:
    """Minimal stand-in for ``tokenizers.Tokenizer`` pair encoding."""

    def __init__(self) -> None:
        self.max_length: int | None = None
        self.pad_id: int | None = None
        self.pad_token: str | None = None
        self.pairs: list[tuple[str, str]] = []

    def enable_truncation(self, max_length: int) -> None:
        self.max_length = max_length

    def enable_padding(self, pad_id: int, pad_token: str) -> None:
        self.pad_id = pad_id
        self.pad_token = pad_token

    def encode_batch(self, pairs: list[tuple[str, str]]) -> list[_Encoding]:
        self.pairs = pairs
        return [_Encoding(ids=[index, 1], attention_mask=[1, 1]) for index, _ in enumerate(pairs)]


class StubSession:
    """Inference session stub recording the feeds it receives."""

    def __init__(self, logits: list[float], inputs: list[str] | None = None) -> None:
        self._logits = logits
        self._inputs = [_Input(name) for name in (inputs or ["input_ids", "attention_mask"])]
        self.feeds: dict[str, Any] | None = None

    def get_inputs(self) -> list[_Input]:
        return self._inputs

    def run(self, output_names: Any, feeds: dict[str, Any]) -> list[np.ndarray]:
        del output_names
        self.feeds = feeds
        return [np.asarray(self._logits, dtype=np.float32).reshape(-1, 1)]


def _sigmoid(value: float) -> float:
    return 1.0 / (1.0 + math.exp(-value))


def test_onnx_reranker_returns_sigmoid_scores_and_feeds_declared_inputs() -> None:
    session = StubSession(logits=[-2.0, 0.0, 2.0])
    tokenizer = StubTokenizer()
    reranker = OnnxCrossEncoder(session, tokenizer)

    scores = reranker.rerank("limpieza dental", ["pasaje a", "pasaje b", "pasaje c"])

    assert scores == [
        pytest.approx(_sigmoid(-2.0)),
        pytest.approx(0.5),
        pytest.approx(_sigmoid(2.0)),
    ]
    assert tokenizer.max_length == 384
    assert tokenizer.pad_id == 1
    assert tokenizer.pad_token == "<pad>"
    assert tokenizer.pairs == [
        ("limpieza dental", "pasaje a"),
        ("limpieza dental", "pasaje b"),
        ("limpieza dental", "pasaje c"),
    ]
    assert session.feeds is not None
    assert set(session.feeds) == {"input_ids", "attention_mask"}
    assert session.feeds["input_ids"].dtype == np.int64
    assert session.feeds["input_ids"].shape == (3, 2)


def test_onnx_reranker_feeds_only_declared_inputs_and_handles_empty() -> None:
    session = StubSession(logits=[1.0, -1.0], inputs=["input_ids"])
    reranker = OnnxCrossEncoder(session, StubTokenizer())

    assert reranker.rerank("consulta", ["uno", "dos"])
    assert session.feeds is not None
    assert set(session.feeds) == {"input_ids"}
    assert reranker.rerank("consulta", []) == []
