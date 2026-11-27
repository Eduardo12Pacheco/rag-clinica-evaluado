"""Unit tests for the deterministic citation validator (D16, S26)."""

from __future__ import annotations

from clinic_rag.domain.citations import (
    CitationReport,
    extract_citations,
    prune,
    split_sentences,
    validate,
)
from clinic_rag.domain.messages import MSG_MEDICAL
from clinic_rag.domain.models import Classification, RetrievedChunk


def _chunk(
    chunk_id: str,
    text: str,
    *,
    risk_flags: list[str] | None = None,
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        doc_id="doc",
        doc_title="Documento",
        version=1,
        ordinal=1,
        text=text,
        index_text=text,
        start=0,
        end=len(text),
        classification=Classification.PUBLIC,
        risk_flags=risk_flags or [],
    )


CONTEXT = [
    _chunk("c1", "La limpieza dental cuesta $40.00 y dura 45 minutos."),
    _chunk("c2", "El blanqueamiento en consultorio dura 90 minutos y cuesta $220.00."),
]


def test_split_sentences_matches_shared_splitter() -> None:
    text = "Primera oración. ¿Segunda?\n- Tercera"
    assert split_sentences(text) == ["Primera oración.", "¿Segunda?", "Tercera"]


def test_trailing_citation_group_stays_with_its_sentence() -> None:
    text = "Atendemos de lunes a viernes de 08:00 a 19:00. [1, 4]"

    assert split_sentences(text) == [text]


def test_extract_citations_supports_both_forms() -> None:
    assert extract_citations("Texto [1]. Otro [2, 3] y [4][5].") == [1, 2, 3, 4, 5]
    assert extract_citations("Sin citas.") == []


def test_valid_answer_with_single_citation() -> None:
    report = validate("La limpieza dental cuesta $40.00 y dura 45 minutos [1].", CONTEXT)
    assert isinstance(report, CitationReport)
    assert report.valid is True
    assert report.citation_accuracy == 1.0
    assert report.sentences[0].supported is True
    assert report.sentences[0].codes == []


def test_missing_citation_is_reported() -> None:
    report = validate("La limpieza dental cuesta $40.00 y dura 45 minutos.", CONTEXT)
    assert report.valid is False
    assert "missing_citation" in report.sentences[0].codes
    assert report.citation_accuracy == 0.0


def test_invalid_citation_is_reported() -> None:
    report = validate("La limpieza dental cuesta $40.00 y dura 45 minutos [9].", CONTEXT)
    assert report.valid is False
    assert "invalid_citation" in report.sentences[0].codes


def test_flagged_source_is_reported() -> None:
    flagged = _chunk("c3", "La limpieza dental cuesta $40.00.", risk_flags=["prompt_injection"])
    report = validate(
        "La limpieza dental cuesta $40.00 y dura 45 minutos [3].",
        [*CONTEXT, flagged],
        flagged_ids={"c3"},
    )
    assert report.valid is False
    assert "flagged_source" in report.sentences[0].codes


def test_unsupported_sentence_is_reported() -> None:
    report = validate(
        "El blanqueamiento dental se realiza en una sola sesión [1].",
        CONTEXT,
    )
    assert report.valid is False
    assert "unsupported" in report.sentences[0].codes


def test_numeric_mismatch_is_reported() -> None:
    report = validate("La limpieza dental cuesta $52.00 y dura 45 minutos [1].", CONTEXT)
    assert report.valid is False
    assert "numeric_mismatch" in report.sentences[0].codes


def test_numbers_and_times_match_by_digits() -> None:
    context = [_chunk("c1", "Atendemos de lunes a viernes de 08:00 a 19:00.")]
    report = validate(
        "Atendemos de lunes a viernes de 08:00 a 19:00 [1].",
        context,
    )
    assert report.valid is True
    assert report.sentences[0].codes == []


def test_multiple_citations_in_one_sentence() -> None:
    context = [
        _chunk("c1", "Atendemos de lunes a viernes de 08:00 a 19:00."),
        _chunk("c2", "La limpieza dental cuesta $40.00."),
    ]
    for marker in ("[1, 2]", "[1][2]"):
        report = validate(
            f"Atendemos de lunes a viernes de 08:00 a 19:00 y la limpieza dental "
            f"cuesta $40.00 {marker}.",
            context,
        )
        assert report.valid is True, report.sentences[0].codes
        assert report.sentences[0].citations == [1, 2]


def test_non_substantive_and_fixed_messages_are_not_checked() -> None:
    assert validate(MSG_MEDICAL, CONTEXT).valid is True
    report = validate("Sí [1].", CONTEXT)
    assert report.valid is True
    assert report.sentences[0].substantive is False


def test_citation_accuracy_is_supported_over_total() -> None:
    answer = (
        "La limpieza dental cuesta $40.00 y dura 45 minutos [1]. "
        "El blanqueamiento dental se realiza en una sola sesión [2]."
    )
    report = validate(answer, CONTEXT)
    assert report.valid is False
    assert report.citation_accuracy == 0.5


def test_prune_keeps_only_supported_sentences() -> None:
    answer = (
        "La limpieza dental cuesta $40.00 y dura 45 minutos [1]. "
        "El blanqueamiento dental se realiza en una sola sesión [2]."
    )
    report = validate(answer, CONTEXT)
    assert prune(answer, report) == "La limpieza dental cuesta $40.00 y dura 45 minutos [1]."


def test_prune_all_unsupported_returns_empty_text() -> None:
    answer = "El blanqueamiento dental se realiza en una sola sesión [2]."
    report = validate(answer, CONTEXT)
    assert prune(answer, report) == ""


def test_abbreviations_keep_a_supported_answer_whole() -> None:
    answer = (
        "Su primera visita es una consulta de valoración de 30 minutos con examen básico, "
        "a cargo de la Dra. Valeria Mendoza o del Dr. Mateo Cevallos [1]."
    )
    context = [
        _chunk(
            "c1",
            "Su primera visita es una consulta de valoración de 30 minutos con examen básico, "
            "a cargo de la Dra. Valeria Mendoza o del Dr. Mateo Cevallos.",
        )
    ]

    report = validate(answer, context)

    assert len(report.sentences) == 1
    assert report.valid is True
    assert report.citation_accuracy == 1.0
    assert report.sentences[0].supported is True
    assert report.sentences[0].codes == []
    assert prune(answer, report) == answer
