"""Deterministic hash embeddings used by CI and the fake profile (D29)."""

from __future__ import annotations

import math

import pytest

from clinic_rag.adapters.embeddings.fake import FakeEmbeddings


@pytest.fixture
def embeddings() -> FakeEmbeddings:
    return FakeEmbeddings()


def _norm(vector: list[float]) -> float:
    return math.sqrt(sum(component * component for component in vector))


def _cos(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_profile_is_fake_hash_256(embeddings: FakeEmbeddings) -> None:
    assert embeddings.profile.provider == "fake"
    assert embeddings.profile.model == "hash"
    assert embeddings.profile.dim == 256
    assert embeddings.profile.id == "fake-hash-256"


def test_vectors_are_unit_norm_and_deterministic(embeddings: FakeEmbeddings) -> None:
    first = embeddings.embed_query("limpieza dental")
    second = embeddings.embed_query("limpieza dental")
    assert len(first) == 256
    assert first == second
    assert _norm(first) == pytest.approx(1.0)


def test_first_components_are_pinned_across_processes(embeddings: FakeEmbeddings) -> None:
    vector = embeddings.embed_query("limpieza dental")
    assert vector[:5] == [
        -0.2182178902359924,
        0.0,
        0.0,
        0.0,
        0.0,
    ]


def test_accent_and_case_variants_are_close(embeddings: FakeEmbeddings) -> None:
    plain = embeddings.embed_query("limpieza dental")
    accented = embeddings.embed_query("Limpiéza dental")
    assert _cos(plain, accented) > 0.9


def test_unrelated_topics_are_far(embeddings: FakeEmbeddings) -> None:
    cleaning = embeddings.embed_query("limpieza dental")
    schedule = embeddings.embed_query("horario sábado")
    assert _cos(cleaning, schedule) < 0.4


def test_empty_text_maps_to_the_unit_bucket_zero(embeddings: FakeEmbeddings) -> None:
    vector = embeddings.embed_query("   ")
    assert vector[0] == 1.0
    assert sum(vector[1:]) == 0.0


def test_batch_preserves_order_and_ignores_empty_input(embeddings: FakeEmbeddings) -> None:
    assert embeddings.embed_documents([]) == []
    vectors = embeddings.embed_documents(["limpieza dental", "horario sábado"])
    assert vectors[0] == embeddings.embed_query("limpieza dental")
    assert vectors[1] == embeddings.embed_query("horario sábado")
    assert vectors[0] != vectors[1]
