"""Property tests for Reciprocal Rank Fusion (S14)."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from clinic_rag.domain.fusion import rrf

_ids = st.text(alphabet="abcd", min_size=1, max_size=1)
_lists = st.lists(st.lists(_ids, max_size=6), max_size=4)


@given(_lists)
def test_rrf_output_is_a_permutation_of_the_union(lists: list[list[str]]) -> None:
    result = rrf(lists)
    union = {item for chunk in lists for item in chunk}
    assert {item for item, _ in result} == union
    assert len(result) == len(union)


@given(_lists)
def test_rrf_scores_are_non_increasing_and_deterministic(lists: list[list[str]]) -> None:
    result = rrf(lists)
    scores = [score for _, score in result]
    assert scores == sorted(scores, reverse=True)
    assert result == rrf(lists)


@given(_lists, st.lists(st.floats(min_value=0, max_value=5), min_size=0, max_size=4))
def test_rrf_with_matching_weights_is_stable(lists: list[list[str]], weights: list[float]) -> None:
    if len(weights) != len(lists):
        return
    result = rrf(lists, weights=weights)
    union = {item for chunk in lists for item in chunk}
    assert {item for item, _ in result} == union
