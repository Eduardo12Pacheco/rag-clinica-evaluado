"""Ollama embeddings adapter (``POST /api/embed``, D11)."""

from __future__ import annotations

from collections.abc import Sequence

import httpx

from clinic_rag.adapters.embeddings._http import parse_vectors, post_json
from clinic_rag.domain.models import EmbeddingProfile

BATCH_SIZE = 16
KEEP_ALIVE = "30m"
CONNECT_TIMEOUT_S = 3.0
KNOWN_DIMENSIONS: dict[str, int] = {"bge-m3": 1024}
DEFAULT_DIMENSION = 1024
OLLAMA_HINT = (
    "Start the shared container with `docker start ollama-agentes` and pull the model with "
    "`docker exec ollama-agentes ollama pull bge-m3`."
)


class OllamaEmbeddings:
    """Local Ollama embedding model served by ``/api/embed``."""

    def __init__(  # noqa: PLR0913 - adapter configuration mirrors the port knobs
        self,
        *,
        base_url: str,
        model: str = "bge-m3",
        batch_size: int = BATCH_SIZE,
        timeout_s: float = 120.0,
        connect_timeout_s: float = CONNECT_TIMEOUT_S,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be positive")
        self._model = model
        self._batch_size = batch_size
        self._dim = KNOWN_DIMENSIONS.get(model, DEFAULT_DIMENSION)
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=httpx.Timeout(timeout_s, connect=connect_timeout_s),
            transport=transport,
        )

    @property
    def profile(self) -> EmbeddingProfile:
        """Identity of the Ollama model; the dimension is confirmed on first use."""
        return EmbeddingProfile(provider="ollama", model=self._model, dim=self._dim)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed documents in fixed batches of 16."""
        if not texts:
            return []
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            batch = list(texts[start : start + self._batch_size])
            payload = post_json(
                self._client,
                "/api/embed",
                {
                    "model": self._model,
                    "input": batch,
                    "truncate": True,
                    "keep_alive": KEEP_ALIVE,
                },
                label="Ollama",
                hint=OLLAMA_HINT,
            )
            batch_vectors = parse_vectors(
                payload,
                expected_count=len(batch),
                label="Ollama",
                hint=OLLAMA_HINT,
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

    def __enter__(self) -> OllamaEmbeddings:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
