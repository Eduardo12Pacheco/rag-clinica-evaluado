"""Tests for normalization, folding, tokenization and sentence splitting."""

from __future__ import annotations

import pytest

from clinic_rag.domain.text import (
    STOPWORDS,
    analyze,
    content_tokens,
    fold,
    normalize,
    sentences,
    tokenize,
)


def test_normalize_applies_nfkc_and_strips_invisible_characters() -> None:
    text = "Limpie\u200bza\u202e dental\ufeff"
    assert normalize(text) == "Limpieza dental"
    # Compatibility characters are normalized to their canonical form.
    assert normalize("ﬁche") == "fiche"


def test_fold_removes_accents_and_lowercases() -> None:
    assert fold("¿CUÁNTO Cuesta la Limpiéza?") == "¿cuanto cuesta la limpieza?"
    assert fold("Samborondón") == "samborondon"


def test_tokenize_drops_single_letters_and_stopwords() -> None:
    tokens = tokenize("¿Cuánto cuesta la limpieza dental en la sede?")
    assert tokens == ["cuesta", "limpieza", "dental", "sede"]
    assert "la" in STOPWORDS
    assert "cuánto" in STOPWORDS


def test_stopwords_are_lowercase_unique() -> None:
    assert len(STOPWORDS) == len(set(STOPWORDS))
    assert all(word == word.lower() for word in STOPWORDS)


def test_analyze_pinned_output_for_the_clinic_query() -> None:
    assert analyze("¿Cuánto cuesta la Limpiéza dental?") == [
        "cuest",
        "limpiez",
        "dental",
    ]


def test_analyze_is_accent_and_case_insensitive() -> None:
    assert analyze("¿Cuánto cuesta la Limpiéza dental?") == analyze(
        "cuanto cuesta la limpieza dental"
    )
    assert analyze("CANCELACIÓN") == analyze("cancelacion")


def test_analyze_keeps_digits_untouched_and_stems_letters() -> None:
    assert "593" in analyze("WhatsApp +593 99 000 0100")
    assert analyze("cancelación") == ["cancel"]
    assert analyze("cancelar") == ["cancel"]


def test_analyze_fold_only_mode_skips_stemming() -> None:
    assert analyze("limpieza", stem=False) == ["limpieza"]
    assert analyze("limpieza", stem=True) == ["limpiez"]


def test_analyze_empty_and_punctuation_only() -> None:
    assert analyze("") == []
    assert analyze("¿¡!?,.;:") == []


def test_sentences_splits_on_punctuation_and_newlines() -> None:
    text = "Primera oración. ¿Segunda pregunta?\n- Viñeta uno\nViñeta dos"
    assert sentences(text) == [
        "Primera oración.",
        "¿Segunda pregunta?",
        "Viñeta uno",
        "Viñeta dos",
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "La cita es con el Dr. Salazar. Llegue 10 minutos antes.",
            ["La cita es con el Dr. Salazar.", "Llegue 10 minutos antes."],
        ),
        (
            "La cita es con la Dra. Mendoza. Llegue 10 minutos antes.",
            ["La cita es con la Dra. Mendoza.", "Llegue 10 minutos antes."],
        ),
        (
            "El Sr. Cevallos llamó por teléfono. La recepción lo atendió.",
            ["El Sr. Cevallos llamó por teléfono.", "La recepción lo atendió."],
        ),
        (
            "La Sra. Paredes confirmó su cita. El equipo la espera.",
            ["La Sra. Paredes confirmó su cita.", "El equipo la espera."],
        ),
        (
            "La Srta. Rivas llegó temprano. La recibió la recepcionista.",
            ["La Srta. Rivas llegó temprano.", "La recibió la recepcionista."],
        ),
        (
            "El Lcdo. Mora firma el informe. La clínica lo archiva.",
            ["El Lcdo. Mora firma el informe.", "La clínica lo archiva."],
        ),
        (
            "La Lcda. Vera revisa la factura. La clínica la entrega.",
            ["La Lcda. Vera revisa la factura.", "La clínica la entrega."],
        ),
        (
            "El Ing. Mora administra la sede. El personal lo conoce.",
            ["El Ing. Mora administra la sede.", "El personal lo conoce."],
        ),
        (
            "El Odont. Salazar atiende la consulta. La clínica abre temprano.",
            ["El Odont. Salazar atiende la consulta.", "La clínica abre temprano."],
        ),
        (
            "Consulte a la Esp. Rivas por su tratamiento. La cita es mañana.",
            ["Consulte a la Esp. Rivas por su tratamiento.", "La cita es mañana."],
        ),
        (
            "La sede está en la Av. Ficticia 101. Llegue temprano.",
            ["La sede está en la Av. Ficticia 101.", "Llegue temprano."],
        ),
        (
            "Le explicaremos a Ud. el plan de tratamiento. Luego decidirá.",
            ["Le explicaremos a Ud. el plan de tratamiento.", "Luego decidirá."],
        ),
        (
            "Le entregaremos a Uds. las indicaciones. Luego decidirán.",
            ["Le entregaremos a Uds. las indicaciones.", "Luego decidirán."],
        ),
        (
            "Traiga cédula, historial, etc. y sus medicamentos. La recepción le ayuda.",
            ["Traiga cédula, historial, etc. y sus medicamentos.", "La recepción le ayuda."],
        ),
        (
            "Use una pasta suave, p. ej. la de la farmacia. La farmacia abre temprano.",
            ["Use una pasta suave, p. ej. la de la farmacia.", "La farmacia abre temprano."],
        ),
        (
            "El expediente No. 123 está listo. La recepción lo revisa.",
            ["El expediente No. 123 está listo.", "La recepción lo revisa."],
        ),
        (
            "El expediente Nro. 123 está listo. La recepción lo revisa.",
            ["El expediente Nro. 123 está listo.", "La recepción lo revisa."],
        ),
        (
            "Llame al Tel. 000-0100 si tiene dudas. La recepción contesta.",
            ["Llame al Tel. 000-0100 si tiene dudas.", "La recepción contesta."],
        ),
    ],
)
def test_sentences_keeps_spanish_abbreviations_inside_sentences(
    text: str, expected: list[str]
) -> None:
    assert sentences(text) == expected


def test_sentences_treats_no_and_etc_as_final_when_context_says_so() -> None:
    # "No." as a one-word answer closes the sentence; it stays an abbreviation
    # only when a number follows ("No. 12").
    assert sentences("¿Abren el domingo? No. Solo de lunes a viernes.") == [
        "¿Abren el domingo?",
        "No.",
        "Solo de lunes a viernes.",
    ]
    assert sentences("El expediente No. 12 está listo.") == [
        "El expediente No. 12 está listo.",
    ]
    # "etc." closes the sentence before an uppercase word, but stays inside the
    # sentence when the list continues in lowercase.
    assert sentences("Traiga cédula, historial, etc. Gracias.") == [
        "Traiga cédula, historial, etc.",
        "Gracias.",
    ]
    assert sentences("Traiga cédula, historial, etc. y sus medicamentos.") == [
        "Traiga cédula, historial, etc. y sus medicamentos.",
    ]


def test_sentences_keeps_single_capital_initials_inside_sentences() -> None:
    text = "La cita es con V. Mendoza y A. Salazar. Llegue temprano."

    assert sentences(text) == ["La cita es con V. Mendoza y A. Salazar.", "Llegue temprano."]


def test_sentences_keeps_decimals_and_ordinals_inside_sentences() -> None:
    assert sentences("La dosis es 1.5 ml y el piso es 3.º. Llegue temprano.") == [
        "La dosis es 1.5 ml y el piso es 3.º.",
        "Llegue temprano.",
    ]
    # A space after the dot must not turn a decimal or ordinal into a break.
    assert sentences("El valor 1. 5 se conserva y el piso 3. º también. Luego vemos.") == [
        "El valor 1. 5 se conserva y el piso 3. º también.",
        "Luego vemos.",
    ]


def test_sentences_still_splits_question_and_exclamation_marks() -> None:
    assert sentences("¿Abre el sábado? ¡Claro que sí! Llegue temprano.") == [
        "¿Abre el sábado?",
        "¡Claro que sí!",
        "Llegue temprano.",
    ]


def test_content_tokens_are_folded_and_not_stemmed() -> None:
    assert content_tokens("La Limpiéza dental") == ["limpieza", "dental"]


def test_sentences_empty_or_whitespace_only() -> None:
    assert sentences("") == []
    assert sentences("   \n  ") == []
