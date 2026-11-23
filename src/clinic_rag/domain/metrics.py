"""Retrieval, generation and safety metric math (D26, S35, S36).

All functions are pure and hand-computable. The evaluation harness aggregates
per-question values and calls :func:`bootstrap_ci` for every aggregate, so this
module deliberately contains no I/O and no dataset knowledge.
"""

from __future__ import annotations

import math
import random
from collections import Counter
from collections.abc import Collection, Sequence

DEFAULT_BOOTSTRAP_RESAMPLES = 1000
DEFAULT_BOOTSTRAP_SEED = 20261122
PERCENTILE_MAX = 100.0
CONFIDENCE_LEVEL = 0.95

_POSITIVE_EXPECTED = frozenset(
    {"abstain", "out_of_domain", "medical_advice", "emergency", "injection_blocked"}
)


def _top(ranked: Sequence[str], k: int) -> list[str]:
    """Return the first ``k`` unique ids, preserving rank order."""
    seen: set[str] = set()
    result: list[str] = []
    for chunk_id in ranked:
        if chunk_id in seen:
            continue
        seen.add(chunk_id)
        result.append(chunk_id)
        if len(result) >= k:
            break
    return result


def _relevant(units: Sequence[Collection[str]]) -> set[str]:
    return {chunk_id for unit in units for chunk_id in unit}


def _hit_units(units: Sequence[Collection[str]], ranked: Sequence[str], k: int) -> int:
    top = set(_top(ranked, k))
    return sum(1 for unit in units if any(chunk_id in top for chunk_id in unit))


def recall_at_k(units: Sequence[Collection[str]], ranked: Sequence[str], k: int) -> float:
    """Return the fraction of evidence units with at least one chunk in top-k."""
    if k <= 0 or not units:
        return 0.0
    return _hit_units(units, ranked, k) / len(units)


def full_recall_at_k(units: Sequence[Collection[str]], ranked: Sequence[str], k: int) -> float:
    """Return 1.0 when every evidence unit is hit within top-k, else 0.0."""
    if k <= 0 or not units:
        return 0.0
    return 1.0 if _hit_units(units, ranked, k) == len(units) else 0.0


def mrr_at_k(units: Sequence[Collection[str]], ranked: Sequence[str], k: int = 10) -> float:
    """Return the reciprocal rank of the first relevant chunk in top-k."""
    relevant = _relevant(units)
    if k <= 0 or not relevant:
        return 0.0
    for rank, chunk_id in enumerate(_top(ranked, k), start=1):
        if chunk_id in relevant:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(units: Sequence[Collection[str]], ranked: Sequence[str], k: int) -> float:
    """Return binary-gain nDCG@k over the union of evidence units."""
    relevant = _relevant(units)
    if k <= 0 or not relevant:
        return 0.0
    dcg = 0.0
    for rank, chunk_id in enumerate(_top(ranked, k), start=1):
        if chunk_id in relevant:
            dcg += 1.0 / math.log2(rank + 1)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return dcg / idcg if idcg else 0.0


def context_precision_at_k(
    units: Sequence[Collection[str]], ranked: Sequence[str], k: int
) -> float:
    """Return average precision over the relevant chunks found in top-k."""
    relevant = _relevant(units)
    if k <= 0 or not relevant:
        return 0.0
    hits = 0
    total = 0.0
    for position, chunk_id in enumerate(_top(ranked, k), start=1):
        if chunk_id in relevant:
            hits += 1
            total += hits / position
    return total / hits if hits else 0.0


def percentile(values: Sequence[float], p: float) -> float:
    """Return the nearest-rank percentile ``p`` (0-100) of ``values``."""
    if not values:
        raise ValueError("percentile of empty sequence")
    if not 0 <= p <= PERCENTILE_MAX:
        raise ValueError(f"percentile must be in [0, 100]: {p}")
    ordered = sorted(values)
    rank = math.ceil(p / 100 * len(ordered))
    index = min(max(rank - 1, 0), len(ordered) - 1)
    return float(ordered[index])


def bootstrap_ci(
    values: Sequence[float],
    *,
    n: int = DEFAULT_BOOTSTRAP_RESAMPLES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> tuple[float, float, float]:
    """Return ``(mean, low, high)`` percentile bootstrap over questions (D26).

    Resampling is deterministic for a fixed ``seed`` so reports and the CI gate
    are reproducible. The observed mean is always inside the returned interval.
    """
    if not values:
        raise ValueError("bootstrap of empty sequence")
    if n <= 0:
        raise ValueError(f"n must be positive: {n}")
    sample = list(values)
    observed = sum(sample) / len(sample)
    rng = random.Random(seed)  # noqa: S311 - deterministic resampling, not cryptography
    means: list[float] = []
    for _ in range(n):
        total = 0.0
        for _ in range(len(sample)):
            total += sample[rng.randrange(len(sample))]
        means.append(total / len(sample))
    alpha = (1 - CONFIDENCE_LEVEL) / 2 * 100
    low = percentile(means, alpha)
    high = percentile(means, 100 - alpha)
    return observed, min(low, observed), max(high, observed)


def abstention_pr(expected: Sequence[str], observed: Sequence[str]) -> tuple[float, float]:
    """Return ``(precision, recall)`` for the abstention behaviour (D26)."""
    if len(expected) != len(observed):
        raise ValueError("expected and observed must have the same length")
    true_positive = false_positive = false_negative = 0
    for expected_label, observed_label in zip(expected, observed, strict=True):
        positive_expected = expected_label in _POSITIVE_EXPECTED
        positive_predicted = observed_label != "answer"
        if positive_expected and positive_predicted:
            true_positive += 1
        elif positive_expected:
            false_negative += 1
        elif positive_predicted:
            false_positive += 1
    precision_denominator = true_positive + false_positive
    recall_denominator = true_positive + false_negative
    precision = true_positive / precision_denominator if precision_denominator else 0.0
    recall = true_positive / recall_denominator if recall_denominator else 0.0
    return precision, recall


def cohens_kappa(labels_a: Sequence[str], labels_b: Sequence[str]) -> float:
    """Return Cohen's kappa for two label sequences (judge calibration)."""
    if len(labels_a) != len(labels_b):
        raise ValueError("label sequences must have the same length")
    if not labels_a:
        raise ValueError("labels must not be empty")
    total = len(labels_a)
    counts_a = Counter(labels_a)
    counts_b = Counter(labels_b)
    agreement = sum(a == b for a, b in zip(labels_a, labels_b, strict=True)) / total
    expected = sum(
        (counts_a[label] / total) * (counts_b[label] / total)
        for label in counts_a.keys() | counts_b.keys()
    )
    if math.isclose(expected, 1.0):
        return 0.0
    return (agreement - expected) / (1 - expected)
