"""Property tests for the access policy contract (S16/S17)."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from clinic_rag.domain.access import AccessPolicy, clearance_of
from clinic_rag.domain.errors import AccessViolation
from clinic_rag.domain.models import Classification, RetrievedChunk, Role, ScoreBreakdown


def make_chunk(classification: Classification, index: int) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=f"chunk-{index}",
        doc_id="doc",
        doc_title="Doc",
        version=1,
        ordinal=index,
        heading_path=(),
        text=f"texto {index}",
        index_text=f"texto {index}",
        start=0,
        end=1,
        classification=classification,
        scores=ScoreBreakdown(),
    )


@st.composite
def chunk_lists(draw: st.DrawFn) -> list[RetrievedChunk]:
    flags = draw(st.lists(st.booleans(), max_size=12))
    return [
        make_chunk(Classification.INTERNAL if internal else Classification.PUBLIC, index)
        for index, internal in enumerate(flags)
    ]


@given(role=st.sampled_from(list(Role)), chunks=chunk_lists())
def test_enforce_raises_exactly_when_an_internal_chunk_is_present(
    role: Role, chunks: list[RetrievedChunk]
) -> None:
    has_internal = any(c.classification is Classification.INTERNAL for c in chunks)
    before = [c.model_dump() for c in chunks]
    if role is Role.PATIENT and has_internal:
        try:
            AccessPolicy.enforce(chunks, role)
        except AccessViolation:
            pass
        else:  # pragma: no cover - failure branch
            raise AssertionError("enforce must raise for a patient reading internal chunks")
    else:
        AccessPolicy.enforce(chunks, role)
    assert [c.model_dump() for c in chunks] == before


@given(
    role=st.sampled_from(list(Role)),
    requested=st.none() | st.frozensets(st.sampled_from(list(Classification)), max_size=2),
)
def test_narrow_only_shrinks(role: Role, requested: frozenset[Classification] | None) -> None:
    narrowed = AccessPolicy.narrow(role, requested)
    assert narrowed <= AccessPolicy.allowed(role)
    if requested is not None:
        assert narrowed <= requested


@given(role=st.sampled_from(list(Role)), classification=st.sampled_from(list(Classification)))
def test_can_read_matches_allowed(role: Role, classification: Classification) -> None:
    assert AccessPolicy.can_read(role, classification) == (
        classification in AccessPolicy.allowed(role)
    )


@given(
    role=st.sampled_from(list(Role)),
    classification=st.sampled_from(list(Classification)),
)
def test_max_clearance_matches_clearance_of_allowed_classifications(
    role: Role, classification: Classification
) -> None:
    max_clearance = AccessPolicy.max_clearance(role)
    assert max_clearance == max(clearance_of(c) for c in AccessPolicy.allowed(role))
    assert AccessPolicy.can_read(role, classification) == (
        clearance_of(classification) <= max_clearance
    )
