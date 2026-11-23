"""Tests for normalization, folding, tokenization and sentence splitting."""

from __future__ import annotations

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


def test_content_tokens_are_folded_and_not_stemmed() -> None:
    assert content_tokens("La Limpiéza dental") == ["limpieza", "dental"]


def test_sentences_empty_or_whitespace_only() -> None:
    assert sentences("") == []
    assert sentences("   \n  ") == []
