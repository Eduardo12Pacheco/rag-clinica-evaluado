"""Deterministic fake reranker (D29)."""

from __future__ import annotations

from clinic_rag.adapters.rerank.fake import FakeReranker


def test_fake_reranker_scores_matching_passages_higher() -> None:
    reranker = FakeReranker()

    scores = reranker.rerank(
        "limpieza dental",
        [
            "La limpieza dental (profilaxis) cuesta $40.00.",
            "El horario de atención es de lunes a viernes.",
            "No podemos dar diagnósticos por este canal.",
        ],
    )

    assert len(scores) == 3
    assert scores[0] > scores[1]
    assert scores[0] > scores[2]
    assert all(0.0 <= score <= 1.25 for score in scores)


def test_fake_reranker_is_deterministic_and_handles_empty_input() -> None:
    reranker = FakeReranker()
    passages = ["Limpieza dental", "Endodoncia", "Ortodoncia"]

    first = reranker.rerank("limpieza dental", passages)
    second = reranker.rerank("limpieza dental", passages)

    assert first == second
    assert reranker.rerank("", passages) == [0.0, 0.0, 0.0]
    assert reranker.rerank("limpieza", []) == []


def test_fake_reranker_rewards_exact_bigrams() -> None:
    reranker = FakeReranker()
    exact, scattered = reranker.rerank(
        "limpieza dental",
        ["limpieza dental en la clínica", "dental limpieza del paciente"],
    )

    assert exact > scattered
