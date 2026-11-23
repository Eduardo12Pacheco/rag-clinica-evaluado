"""Property tests for metric bounds and deterministic bootstrap CIs (S35/S36)."""

from __future__ import annotations

import math

from hypothesis import given
from hypothesis import strategies as st

from clinic_rag.domain.metrics import (
    abstention_pr,
    bootstrap_ci,
    cohens_kappa,
    context_precision_at_k,
    full_recall_at_k,
    mrr_at_k,
    ndcg_at_k,
    recall_at_k,
)

_ids = st.sampled_from(["a", "b", "c", "d", "e"])
_units = st.lists(st.sets(_ids, min_size=1, max_size=2), max_size=5)
_ranked = st.lists(_ids, max_size=8)
_k = st.integers(min_value=1, max_value=8)


@given(_units, _ranked, _k)
def test_retrieval_metrics_are_bounded(units: list[set[str]], ranked: list[str], k: int) -> None:
    for value in (
        recall_at_k(units, ranked, k),
        full_recall_at_k(units, ranked, k),
        mrr_at_k(units, ranked, k),
        ndcg_at_k(units, ranked, k),
        context_precision_at_k(units, ranked, k),
    ):
        assert 0.0 <= value <= 1.0
        assert not math.isnan(value)


@given(st.lists(st.sampled_from(["answer", "abstain", "emergency"]), max_size=8))
def test_abstention_rates_are_bounded(expected: list[str]) -> None:
    observed = [item if item != "emergency" else "answer" for item in expected]
    precision, recall = abstention_pr(expected, observed)
    assert 0.0 <= precision <= 1.0
    assert 0.0 <= recall <= 1.0


@given(st.lists(st.floats(min_value=0, max_value=1, allow_nan=False), min_size=1, max_size=20))
def test_bootstrap_ci_brackets_the_mean_and_is_deterministic(values: list[float]) -> None:
    mean, low, high = bootstrap_ci(values, n=100, seed=20261122)
    assert 0.0 <= low <= mean <= high <= 1.0
    assert (mean, low, high) == bootstrap_ci(values, n=100, seed=20261122)


@given(
    st.lists(st.sampled_from(["yes", "no", "maybe"]), min_size=1, max_size=10),
    st.lists(st.sampled_from(["yes", "no", "maybe"]), min_size=1, max_size=10),
)
def test_cohens_kappa_is_bounded(a: list[str], b: list[str]) -> None:
    if len(a) != len(b):
        return
    value = cohens_kappa(a, b)
    assert -1.0 <= value <= 1.0
