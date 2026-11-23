"""Unit tests for Reciprocal Rank Fusion (D9, S14)."""

from __future__ import annotations

import pytest

from clinic_rag.domain.fusion import rrf


def test_rrf_hand_computed_example() -> None:
    result = rrf([["a", "b", "c"], ["c", "a", "d"]])
    scores = dict(result)
    assert scores["a"] == pytest.approx(1 / 61 + 1 / 62)
    assert scores["c"] == pytest.approx(1 / 63 + 1 / 61)
    assert scores["b"] == pytest.approx(1 / 62)
    assert scores["d"] == pytest.approx(1 / 63)
    assert [item for item, _ in result] == ["a", "c", "b", "d"]


def test_rrf_ties_break_by_chunk_id_ascending() -> None:
    assert rrf([["b"], ["a"]]) == [("a", pytest.approx(1 / 61)), ("b", pytest.approx(1 / 61))]
    assert [item for item, _ in rrf([["z", "y"], ["y", "z"]])] == ["y", "z"]


def test_rrf_single_list_keeps_order() -> None:
    assert [item for item, _ in rrf([["c", "a", "b"]])] == ["c", "a", "b"]


def test_rrf_empty_lists() -> None:
    assert rrf([]) == []
    assert rrf([[], []]) == []


def test_rrf_weights_scale_contributions() -> None:
    result = dict(rrf([["a"], ["b"]], weights=[2.0, 0.5]))
    assert result["a"] == pytest.approx(2.0 / 61)
    assert result["b"] == pytest.approx(0.5 / 61)


def test_rrf_custom_k() -> None:
    assert dict(rrf([["a"]], k=10))["a"] == pytest.approx(1 / 11)


def test_rrf_duplicate_in_one_list_uses_first_rank() -> None:
    result = dict(rrf([["a", "a", "b"]]))
    assert result["a"] == pytest.approx(1 / 61)
    assert result["b"] == pytest.approx(1 / 63)


def test_rrf_rejects_invalid_arguments() -> None:
    with pytest.raises(ValueError, match="k must be positive"):
        rrf([["a"]], k=0)
    with pytest.raises(ValueError, match="weights"):
        rrf([["a"], ["b"]], weights=[1.0])
    with pytest.raises(ValueError, match="non-negative"):
        rrf([["a"]], weights=[-1.0])
