"""Property tests for the citation validator (S26)."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from clinic_rag.domain.citations import prune, validate
from clinic_rag.domain.models import Classification, RetrievedChunk

SENTENCES = [
    "La limpieza dental cuesta $40.00 y dura 45 minutos.",
    "El blanqueamiento en consultorio dura 90 minutos y cuesta $220.00.",
    "Atendemos de lunes a viernes de 08:00 a 19:00.",
    "La sede Urdesa tiene parqueadero gratuito para pacientes.",
]


def _chunk(index: int, text: str) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=f"c{index}",
        doc_id="doc",
        doc_title="Documento",
        version=1,
        ordinal=index,
        text=text,
        index_text=text,
        start=0,
        end=len(text),
        classification=Classification.PUBLIC,
    )


CONTEXT = [_chunk(index + 1, text) for index, text in enumerate(SENTENCES)]


@st.composite
def _answers(draw: st.DrawFn) -> str:
    size = draw(st.integers(min_value=0, max_value=4))
    parts: list[str] = []
    for _ in range(size):
        sentence = draw(st.sampled_from(SENTENCES))
        marker = draw(st.sampled_from(["", " [1]", " [2]", " [9]", " [1][2]", " [1, 2]"]))
        parts.append(sentence + marker)
    return " ".join(parts)


@given(_answers())
def test_validator_is_total_and_bounded(answer: str) -> None:
    report = validate(answer, CONTEXT)
    assert 0.0 <= report.citation_accuracy <= 1.0
    substantive = [sentence for sentence in report.sentences if sentence.substantive]
    assert report.valid == all(sentence.supported for sentence in substantive)
    for sentence in report.sentences:
        if sentence.supported:
            assert "flagged_source" not in sentence.codes
            assert "invalid_citation" not in sentence.codes


@given(_answers())
def test_prune_keeps_only_supported_sentences(answer: str) -> None:
    report = validate(answer, CONTEXT)
    pruned = prune(answer, report)
    supported = [sentence.text for sentence in report.sentences if sentence.supported]
    assert pruned == " ".join(supported)
    if not supported:
        assert pruned == ""
