"""Deterministic hash embeddings for CI, tests and the offline fake profile.

The algorithm is fixed by D29 so two processes (and two machines) produce the
same vectors: analyzed Spanish tokens plus character trigrams of long tokens are
hashed into 256 buckets with a signed ``1 + ln(tf)`` weight, then L2-normalised.
Only ``hashlib`` (never Python's salted ``hash``) is used.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from collections.abc import Sequence

from clinic_rag.domain.models import EmbeddingProfile
from clinic_rag.domain.text import analyze

DIM = 256
TOKEN_WEIGHT = 1.0
TRIGRAM_WEIGHT = 0.5
MIN_TRIGRAM_TOKEN = 4


def _bucket_and_sign(token: str) -> tuple[int, float]:
    """Return the stable bucket and sign of one token.

    D29 takes the bucket from the little-endian 8-byte digest and the sign from
    the next byte; ``digest[1]`` is the next byte after the low byte selected by
    ``% 256``. That reading keeps one single hash call per token.
    """
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    bucket = int.from_bytes(digest, "little") % DIM
    sign = 1.0 if digest[1] & 1 else -1.0
    return bucket, sign


class FakeEmbeddings:
    """Deterministic, dependency-free implementation of ``EmbeddingsPort``."""

    def __init__(self, dim: int = DIM) -> None:
        if dim != DIM:
            raise ValueError("FakeEmbeddings is fixed at 256 dimensions by D29.")
        self._profile = EmbeddingProfile(provider="fake", model="hash", dim=dim)

    @property
    def profile(self) -> EmbeddingProfile:
        """Identity of the deterministic fake embedder."""
        return self._profile

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed every document with the deterministic hash algorithm."""
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        """Embed one query exactly like a document."""
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        tokens = analyze(text)
        counts: Counter[tuple[str, float]] = Counter()
        for token in tokens:
            counts[(token, TOKEN_WEIGHT)] += 1
            if len(token) >= MIN_TRIGRAM_TOKEN:
                padded = f"^{token}$"
                for index in range(len(padded) - 2):
                    counts[(padded[index : index + 3], TRIGRAM_WEIGHT)] += 1
        vector = [0.0] * DIM
        for (token, weight), frequency in counts.items():
            bucket, sign = _bucket_and_sign(token)
            vector[bucket] += sign * weight * (1.0 + math.log(frequency))
        norm = math.sqrt(sum(component * component for component in vector))
        if norm == 0.0:
            return [1.0, *([0.0] * (DIM - 1))]
        return [component / norm for component in vector]
