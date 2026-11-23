"""Tests for the role-to-clearance access policy."""

from __future__ import annotations

import pytest

from clinic_rag.domain.access import AccessPolicy, clearance_of
from clinic_rag.domain.errors import AccessViolation
from clinic_rag.domain.models import Classification, RetrievedChunk, Role, ScoreBreakdown


def chunk(classification: Classification, chunk_id: str = "c1") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        doc_id="doc",
        doc_title="Doc",
        version=1,
        ordinal=1,
        heading_path=(),
        text="texto",
        index_text="texto",
        start=0,
        end=5,
        classification=classification,
        scores=ScoreBreakdown(),
    )


def test_clearance_values() -> None:
    assert clearance_of(Classification.PUBLIC) == 0
    assert clearance_of(Classification.INTERNAL) == 1
    assert AccessPolicy.max_clearance(Role.PATIENT) == 0
    assert AccessPolicy.max_clearance(Role.OPERATOR) == 1


def test_allowed_classifications_per_role() -> None:
    assert AccessPolicy.allowed(Role.PATIENT) == frozenset({Classification.PUBLIC})
    assert AccessPolicy.allowed(Role.OPERATOR) == frozenset(
        {Classification.PUBLIC, Classification.INTERNAL}
    )


def test_can_read() -> None:
    assert AccessPolicy.can_read(Role.PATIENT, Classification.PUBLIC)
    assert not AccessPolicy.can_read(Role.PATIENT, Classification.INTERNAL)
    assert AccessPolicy.can_read(Role.OPERATOR, Classification.INTERNAL)


def test_narrow_can_only_shrink_the_role_scope() -> None:
    requested = {Classification.PUBLIC, Classification.INTERNAL}
    assert AccessPolicy.narrow(Role.PATIENT, requested) == frozenset({Classification.PUBLIC})
    assert AccessPolicy.narrow(Role.OPERATOR, requested) == frozenset(
        {Classification.PUBLIC, Classification.INTERNAL}
    )
    assert AccessPolicy.narrow(Role.PATIENT, {Classification.INTERNAL}) == frozenset()
    assert AccessPolicy.narrow(Role.OPERATOR, None) == AccessPolicy.allowed(Role.OPERATOR)


def test_enforce_accepts_public_chunks_for_patients() -> None:
    chunks = [chunk(Classification.PUBLIC, "a"), chunk(Classification.PUBLIC, "b")]
    before = [c.model_dump() for c in chunks]
    AccessPolicy.enforce(chunks, Role.PATIENT)
    assert [c.model_dump() for c in chunks] == before


def test_enforce_raises_for_any_internal_chunk() -> None:
    chunks = [chunk(Classification.PUBLIC, "a"), chunk(Classification.INTERNAL, "b")]
    with pytest.raises(AccessViolation):
        AccessPolicy.enforce(chunks, Role.PATIENT)
    AccessPolicy.enforce(chunks, Role.OPERATOR)


def test_enforce_empty_list_is_a_no_op() -> None:
    AccessPolicy.enforce([], Role.PATIENT)
