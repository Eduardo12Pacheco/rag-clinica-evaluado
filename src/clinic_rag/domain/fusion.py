"""Reciprocal Rank Fusion (D9, S14).

RRF combines any number of ranked candidate lists without needing comparable
scores across retrieval backends. Ties are broken by ``chunk_id`` so the result
is deterministic, which the experiment grid relies on.
"""

from __future__ import annotations

from collections.abc import Sequence

DEFAULT_RRF_K = 60


def rrf(
    lists: Sequence[Sequence[str]],
    k: int = DEFAULT_RRF_K,
    weights: Sequence[float] | None = None,
) -> list[tuple[str, float]]:
    """Fuse ranked id lists into ``(chunk_id, score)`` sorted by score then id.

    ``k`` is the RRF rank constant (60 in D9). ``weights`` optionally scales the
    contribution of each list; it must match ``lists`` and be non-negative.
    Duplicate ids within one list keep their first rank only.
    """
    if k <= 0:
        raise ValueError(f"k must be positive: {k}")
    if weights is not None:
        if len(weights) != len(lists):
            raise ValueError("weights must match the number of ranked lists")
        if any(weight < 0 for weight in weights):
            raise ValueError("weights must be non-negative")

    scores: dict[str, float] = {}
    for list_index, ranked in enumerate(lists):
        weight = 1.0 if weights is None else weights[list_index]
        seen: set[str] = set()
        for rank, chunk_id in enumerate(ranked, start=1):
            if chunk_id in seen:
                continue
            seen.add(chunk_id)
            scores[chunk_id] = scores.get(chunk_id, 0.0) + weight / (k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))
