"""OpenAI embeddings adapter (D11): direct httpx call, no tiktoken dependency.

The adapter talks to the documented ``/embeddings`` endpoint with
``encoding_format: float`` so it never sends token arrays and never downloads
BPE files at runtime. The key is held only by the HTTP client and is never
logged or included in an error message.
"""

from __future__ import annotations

from collections.abc import Sequence

import httpx

from clinic_rag.adapters.embeddings._http import parse_vectors, post_json
from clinic_rag.domain.errors import ConfigError
from clinic_rag.domain.models import EmbeddingProfile

BATCH_SIZE = 16
DEFAULT_DIMENSION = 1536
CONNECT_TIMEOUT_S = 3.0
OPENAI_HINT = (
    "Set OPENAI_API_KEY (or save the key in the clinic data directory) and verify "
    "the configured OpenAI base URL."
)


class OpenAIEmbeddings:
    """OpenAI-compatible embeddings served by ``/embeddings``."""

    def __init__(  # noqa: PLR0913 - adapter configuration mirrors the port knobs
        self,
        *,
        base_url: str,
        api_key: str,
        model: str = "text-embedding-3-small",
        batch_size: int = BATCH_SIZE,
        timeout_s: float = 120.0,
        connect_timeout_s: float = CONNECT_TIMEOUT_S,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        key = api_key.strip()
        if not key:
            raise ConfigError("The OpenAI API key must not be empty.")
        if any(char in key for char in ("\n", "\r", "\x00")):
            raise ConfigError("The OpenAI API key must be a single line without NUL bytes.")
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        self._model = model
        self._batch_size = batch_size
        self._dim = DEFAULT_DIMENSION
        self._api_key = key
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=httpx.Timeout(timeout_s, connect=connect_timeout_s),
            transport=transport,
        )

    @property
    def profile(self) -> EmbeddingProfile:
        """Identity of the OpenAI model; the dimension is confirmed on first use."""
        return EmbeddingProfile(provider="openai", model=self._model, dim=self._dim)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed documents in fixed batches of 16."""
        if not texts:
            return []
        headers = {"Authorization": f"Bearer {self._api_key}"}
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = list(texts[start : start + self._batch_size])
            payload = post_json(
                self._client,
                "/embeddings",
                {
                    "model": self._model,
                    "input": batch,
                    "encoding_format": "float",
                },
                label="OpenAI",
                hint=OPENAI_HINT,
                headers=headers,
            )
            batch_vectors = parse_vectors(
                payload,
                expected_count=len(batch),
                label="OpenAI",
                hint=OPENAI_HINT,
                sort_by_index=True,
            )
            self._dim = len(batch_vectors[0])
            vectors.extend(batch_vectors)
        return vectors

    def embed_query(self, text: str) -> list[float]:
        """Embed one query with the same model and normalisation."""
        return self.embed_documents([text])[0]

    def close(self) -> None:
        """Close the underlying HTTP client."""
        self._client.close()

    def __enter__(self) -> OpenAIEmbeddings:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
