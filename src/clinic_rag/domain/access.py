"""Role-to-clearance access policy (D10, S16, S17).

This module is the single source of truth for what a role may read. It is pure
and free of I/O: adapters apply the resulting clearance inside SQL, and the
retrieval service calls ``enforce`` again after fusion and reranking.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from clinic_rag.domain.errors import AccessViolation
from clinic_rag.domain.models import Classification, RetrievedChunk, Role

_CLEARANCE: dict[Classification, int] = {
    Classification.PUBLIC: 0,
    Classification.INTERNAL: 1,
}

_ALLOWED: dict[Role, frozenset[Classification]] = {
    Role.PATIENT: frozenset({Classification.PUBLIC}),
    Role.OPERATOR: frozenset({Classification.PUBLIC, Classification.INTERNAL}),
}


def clearance_of(classification: Classification) -> int:
    """Return the numeric clearance required to read a classification."""
    return _CLEARANCE[classification]


class AccessPolicy:
    """Deterministic clearance rules shared by every interface."""

    @staticmethod
    def max_clearance(role: Role) -> int:
        """Return the highest clearance value the role may read."""
        return max(clearance_of(item) for item in _ALLOWED[role])

    @staticmethod
    def allowed(role: Role) -> frozenset[Classification]:
        """Return the classifications readable by the role."""
        return _ALLOWED[role]

    @staticmethod
    def can_read(role: Role, classification: Classification) -> bool:
        """Return whether the role may read one classification."""
        return classification in _ALLOWED[role]

    @staticmethod
    def narrow(role: Role, requested: Iterable[Classification] | None) -> frozenset[Classification]:
        """Intersect a requested filter with the role scope; never widen it."""
        allowed = _ALLOWED[role]
        if requested is None:
            return allowed
        return allowed.intersection(requested)

    @staticmethod
    def enforce(chunks: Sequence[RetrievedChunk], role: Role) -> None:
        """Raise ``AccessViolation`` if any chunk is above the role's clearance.

        The input sequence is never mutated; callers decide whether to abort or
        drop offending chunks after the exception.
        """
        allowed = _ALLOWED[role]
        offending = [chunk.chunk_id for chunk in chunks if chunk.classification not in allowed]
        if offending:
            raise AccessViolation(
                f"role {role.value} cannot read {len(offending)} chunk(s): "
                + ", ".join(offending[:5])
            )
