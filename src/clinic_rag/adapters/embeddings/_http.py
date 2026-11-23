"""Shared HTTP helpers for the Ollama and OpenAI embedding adapters (D11)."""

from __future__ import annotations

import math
import time
from typing import Any

import httpx

from clinic_rag.domain.errors import EmbeddingUnavailable

RETRY_DELAYS: tuple[float, ...] = (0.5, 1.5)
HTTP_ERROR_THRESHOLD = 400


def post_json(  # noqa: PLR0913 - the label/hint pair keeps errors actionable
    client: httpx.Client,
    url: str,
    payload: dict[str, Any],
    *,
    label: str,
    hint: str,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """POST JSON, retrying only transport errors (never an HTTP error status)."""
    for _attempt, delay in enumerate((*RETRY_DELAYS, None)):
        try:
            response = client.post(url, json=payload, headers=headers)
        except httpx.TransportError as exc:
            if delay is None:
                raise EmbeddingUnavailable(
                    f"{label} embeddings request failed after 3 attempts "
                    f"({type(exc).__name__}). {hint}"
                ) from exc
            time.sleep(delay)
            continue
        if response.status_code >= HTTP_ERROR_THRESHOLD:
            raise EmbeddingUnavailable(
                f"{label} embeddings request failed with HTTP {response.status_code}. {hint}"
            )
        try:
            body = response.json()
        except ValueError as exc:
            raise EmbeddingUnavailable(
                f"{label} embeddings returned an invalid JSON body. {hint}"
            ) from exc
        if not isinstance(body, dict):
            raise EmbeddingUnavailable(f"{label} embeddings returned a non-object body. {hint}")
        return body
    raise AssertionError("unreachable retry loop")  # pragma: no cover


def parse_vectors(
    payload: dict[str, Any],
    *,
    expected_count: int,
    label: str,
    hint: str,
    sort_by_index: bool = False,
) -> list[list[float]]:
    """Extract, order, validate and L2-normalise the returned vectors."""
    raw = payload.get("embeddings", payload.get("data"))
    if not isinstance(raw, list) or len(raw) != expected_count:
        raise EmbeddingUnavailable(
            f"{label} embeddings returned {type(raw).__name__} with an unexpected count; "
            f"expected {expected_count}. {hint}"
        )
    if sort_by_index:
        if not all(isinstance(item, dict) for item in raw):
            raise EmbeddingUnavailable(f"{label} embeddings returned malformed items. {hint}")
        raw = sorted(raw, key=lambda item: int(item.get("index", 0)))
    vectors: list[list[float]] = []
    for item in raw:
        embedding = item.get("embedding") if isinstance(item, dict) else item
        if not isinstance(embedding, list) or not embedding:
            raise EmbeddingUnavailable(f"{label} embeddings returned an empty vector. {hint}")
        try:
            values = [float(component) for component in embedding]
        except (TypeError, ValueError) as exc:
            raise EmbeddingUnavailable(
                f"{label} embeddings returned a non-numeric vector. {hint}"
            ) from exc
        if any(not math.isfinite(value) for value in values):
            raise EmbeddingUnavailable(f"{label} embeddings returned a non-finite vector. {hint}")
        norm = math.sqrt(sum(value * value for value in values))
        if norm == 0.0:
            raise EmbeddingUnavailable(f"{label} embeddings returned a zero vector. {hint}")
        vectors.append([value / norm for value in values])
    dimensions = {len(vector) for vector in vectors}
    if len(dimensions) > 1:
        raise EmbeddingUnavailable(
            f"{label} embeddings returned vectors with inconsistent dimensions. {hint}"
        )
    return vectors
