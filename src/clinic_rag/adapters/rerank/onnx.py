"""ONNX cross-encoder reranker with injectable session and tokenizer (D18).

The real model is the multilingual ``mmarco-mMiniLMv2-L12-H384-v1`` cross-encoder
shipped as an int8 ONNX graph. Tests inject a stub session and tokenizer, so the
118 MB download never happens in CI. Only declared session inputs are fed.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from clinic_rag.application.ports import RerankerFiles

MAX_TOKENS = 384
PAD_ID = 1
PAD_TEXT = "<pad>"


class OnnxCrossEncoder:
    """Sigmoid cross-encoder scores over ``(query, passage)`` pairs."""

    def __init__(
        self,
        session: Any,
        tokenizer: Any,
        *,
        name: str = "onnx-mmarco-mMiniLMv2-L12-H384-v1",
    ) -> None:
        self._session = session
        self._tokenizer = tokenizer
        self._name = name
        tokenizer.enable_truncation(max_length=MAX_TOKENS)
        tokenizer.enable_padding(pad_id=PAD_ID, pad_token=PAD_TEXT)

    @property
    def name(self) -> str:
        """Human-readable reranker name used by traces."""
        return self._name

    @classmethod
    def from_paths(cls, paths: RerankerFiles) -> OnnxCrossEncoder:
        """Load the tokenizer and ONNX session from downloaded files."""
        import onnxruntime as ort  # noqa: PLC0415 - optional extra, lazy import
        from tokenizers import Tokenizer  # noqa: PLC0415 - optional extra, lazy import

        tokenizer = Tokenizer.from_file(str(paths.tokenizer))
        session = ort.InferenceSession(
            str(paths.model),
            providers=["CPUExecutionProvider"],
        )
        return cls(session, tokenizer)

    def rerank(self, query: str, passages: Sequence[str]) -> list[float]:
        """Return one sigmoid relevance score per passage."""
        if not passages:
            return []
        encodings = self._tokenizer.encode_batch([(query, passage) for passage in passages])
        feeds: dict[str, Any] = {
            "input_ids": np.asarray([encoding.ids for encoding in encodings], dtype=np.int64),
            "attention_mask": np.asarray(
                [encoding.attention_mask for encoding in encodings], dtype=np.int64
            ),
        }
        declared = {item.name for item in self._session.get_inputs()}
        feeds = {key: value for key, value in feeds.items() if key in declared}
        logits = np.asarray(self._session.run(None, feeds)[0], dtype=np.float64).reshape(-1)
        return [float(value) for value in 1.0 / (1.0 + np.exp(-np.clip(logits, -60.0, 60.0)))]


__all__ = ["MAX_TOKENS", "OnnxCrossEncoder"]
