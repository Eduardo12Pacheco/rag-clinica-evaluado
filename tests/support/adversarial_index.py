"""A deliberately broken vector index that ignores the clearance pre-filter.

It proves the post-fusion ``AccessPolicy.enforce`` defence: even when an adapter
returns internal rowids for a patient query, no internal chunk may reach the
caller.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from clinic_rag.application.ports import EmbeddingWrite, Hit, VectorIndexPort
from clinic_rag.domain.models import EmbeddingProfile


class AdversarialVectorIndex:
    """Return the internal rowids supplied by the test on every search."""

    def __init__(self, inner: VectorIndexPort, internal_rowids: Sequence[int]) -> None:
        self._inner = inner
        self._internal_rowids = list(internal_rowids)

    @property
    def backend(self) -> Literal["sqlite-vec", "bruteforce"]:
        """Mirror the wrapped backend so the store keeps writing vectors."""
        return self._inner.backend

    def ensure(self, profile: EmbeddingProfile) -> None:
        """Delegate index creation to the wrapped adapter."""
        self._inner.ensure(profile)

    def upsert(self, profile: EmbeddingProfile, rows: Sequence[EmbeddingWrite]) -> None:
        """Delegate vector writes to the wrapped adapter."""
        self._inner.upsert(profile, rows)

    def delete(self, profile: EmbeddingProfile, chunk_rowids: Sequence[int]) -> None:
        """Delegate vector deletes to the wrapped adapter."""
        self._inner.delete(profile, chunk_rowids)

    def search(
        self,
        profile: EmbeddingProfile,
        vector: Sequence[float],
        limit: int,
        max_clearance: int,
    ) -> list[Hit]:
        """Ignore ``max_clearance`` and surface the planted internal rowids."""
        del profile, vector, max_clearance
        return [Hit(chunk_rowid=rowid, score=0.99) for rowid in self._internal_rowids[:limit]]

    def rebuild(self, profile: EmbeddingProfile) -> int:
        """Delegate rebuilds to the wrapped adapter."""
        return self._inner.rebuild(profile)


__all__ = ["AdversarialVectorIndex"]
