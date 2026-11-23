"""Deterministic lexical fake reranker (D29).

The score is ``coverage(query ∩ passage) / 1 + 0.25 * bigram_overlap`` over the
shared Spanish analyzer. It is intentionally simple: the fake reranker exists to
exercise the rerank path deterministically in CI, never to approximate a
cross-encoder.
"""

from __future__ import annotations

from collections.abc import Sequence

from clinic_rag.domain.text import analyze

BIGRAM_WEIGHT = 0.25


def _bigrams(tokens: Sequence[str]) -> set[tuple[str, str]]:
    return {(tokens[index], tokens[index + 1]) for index in range(len(tokens) - 1)}


class FakeReranker:
    """Deterministic lexical reranker used by the fake profile."""

    @property
    def name(self) -> str:
        """Human-readable reranker name."""
        return "fake-lexical"

    def rerank(self, query: str, passages: Sequence[str]) -> list[float]:
        """Return one deterministic relevance score per passage."""
        query_tokens = analyze(query)
        if not query_tokens:
            return [0.0 for _ in passages]
        query_set = set(query_tokens)
        query_bigrams = _bigrams(query_tokens)
        scores: list[float] = []
        for passage in passages:
            passage_tokens = analyze(passage)
            passage_set = set(passage_tokens)
            coverage = len(query_set & passage_set) / len(query_set)
            shared_bigrams = len(query_bigrams & _bigrams(passage_tokens))
            bigram_overlap = shared_bigrams / len(query_bigrams) if query_bigrams else 0.0
            scores.append(coverage + BIGRAM_WEIGHT * bigram_overlap)
        return scores


__all__ = ["FakeReranker"]
