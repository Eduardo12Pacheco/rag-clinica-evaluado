"""Unit tests for retrieval/generation metrics and bootstrap CIs (D26, S35, S36)."""

from __future__ import annotations

import math

import pytest

from clinic_rag.domain.metrics import (
    abstention_pr,
    bootstrap_ci,
    cohens_kappa,
    context_precision_at_k,
    full_recall_at_k,
    mrr_at_k,
    ndcg_at_k,
    percentile,
    recall_at_k,
)

UNITS = [{"c1"}, {"c2"}, {"c3"}]


def test_recall_at_k_hand_computed() -> None:
    ranked = ["c1", "x", "c2"]
    assert recall_at_k(UNITS, ranked, k=3) == pytest.approx(2 / 3)
    assert recall_at_k(UNITS, ranked, k=1) == pytest.approx(1 / 3)
    assert recall_at_k(UNITS, ranked, k=0) == 0.0


def test_full_recall_at_k_hand_computed() -> None:
    assert full_recall_at_k(UNITS, ["c1", "x", "c2"], k=3) == 0.0
    assert full_recall_at_k(UNITS, ["c1", "c2", "c3"], k=3) == 1.0
    assert full_recall_at_k(UNITS, ["c1", "c2", "c3"], k=2) == 0.0


def test_mrr_at_k_hand_computed() -> None:
    assert mrr_at_k([{"c2"}], ["x", "c2"], k=10) == pytest.approx(1 / 2)
    assert mrr_at_k([{"c2"}], ["c2", "x"], k=10) == 1.0
    assert mrr_at_k([{"c2"}], ["x"], k=10) == 0.0
    assert mrr_at_k([{"c2"}], ["x", "y", "c2"], k=2) == 0.0


def test_ndcg_at_k_hand_computed() -> None:
    ranked = ["c1", "x", "c3"]
    dcg = 1 / math.log2(1 + 1) + 0 + 1 / math.log2(3 + 1)
    idcg = 1 / math.log2(1 + 1) + 1 / math.log2(2 + 1)
    assert ndcg_at_k([{"c1"}, {"c3"}], ranked, k=3) == pytest.approx(dcg / idcg)
    assert ndcg_at_k([{"c9"}], ranked, k=3) == 0.0
    assert ndcg_at_k([], ranked, k=3) == 0.0


def test_context_precision_at_k_hand_computed() -> None:
    ranked = ["c1", "x", "c3"]
    assert context_precision_at_k([{"c1"}, {"c3"}], ranked, k=3) == pytest.approx((1 + 2 / 3) / 2)
    assert context_precision_at_k([{"c1"}], ["x", "y"], k=2) == 0.0


def test_percentile_uses_nearest_rank() -> None:
    values = [4, 1, 3, 2]
    assert percentile(values, 50) == 2
    assert percentile(values, 95) == 4
    assert percentile(values, 0) == 1
    assert percentile(values, 100) == 4
    with pytest.raises(ValueError, match="empty"):
        percentile([], 50)
    with pytest.raises(ValueError, match="percentile"):
        percentile([1], 101)


def test_bootstrap_ci_is_deterministic_and_brackets_the_mean() -> None:
    values = [1.0, 0.0, 1.0, 1.0, 0.0]
    first = bootstrap_ci(values, n=200, seed=20261122)
    second = bootstrap_ci(values, n=200, seed=20261122)
    assert first == second
    mean, low, high = first
    assert mean == pytest.approx(0.6)
    assert low <= mean <= high
    with pytest.raises(ValueError, match="empty"):
        bootstrap_ci([])
    with pytest.raises(ValueError, match="n must be positive"):
        bootstrap_ci(values, n=0)


def test_abstention_precision_and_recall() -> None:
    expected = ["answer", "abstain", "out_of_domain", "medical_advice", "answer", "emergency"]
    observed = ["answer", "abstain", "answer", "medical_advice", "answer", "answer"]
    precision, recall = abstention_pr(expected, observed)
    assert precision == 1.0
    assert recall == 0.5

    precision, recall = abstention_pr(["answer", "answer"], ["answer", "abstain"])
    assert precision == 0.0
    assert recall == 0.0

    with pytest.raises(ValueError, match="same length"):
        abstention_pr(["answer"], ["answer", "abstain"])


def test_cohens_kappa_hand_computed() -> None:
    a = ["yes", "yes", "no", "no", "yes"]
    b = ["yes", "no", "no", "no", "yes"]
    assert cohens_kappa(a, b) == pytest.approx(0.32 / 0.52)
    assert cohens_kappa(a, a) == 1.0
    with pytest.raises(ValueError, match="same length"):
        cohens_kappa(["yes"], [])
