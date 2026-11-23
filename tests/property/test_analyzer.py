"""Property tests for the Spanish analyzer (S12)."""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from clinic_rag.domain.text import analyze

ASCII_LOWER = "abcdefghijklmnopqrstuvwxyz0123456789 "
SPANISH_ALPHABET = "abcdefghijklmnopqrstuvwxyzáéíóúñü "


@given(text=st.text())
def test_analyze_never_raises_on_arbitrary_unicode(text: str) -> None:
    result = analyze(text)
    assert isinstance(result, list)
    assert all(isinstance(token, str) and token for token in result)


@given(text=st.text(alphabet=SPANISH_ALPHABET, max_size=120))
def test_analyze_is_idempotent_on_its_own_joined_output(text: str) -> None:
    tokens = analyze(text, stem=False)
    assert analyze(" ".join(tokens), stem=False) == tokens


@given(text=st.text(alphabet=ASCII_LOWER, max_size=120))
def test_analyze_is_case_insensitive_for_letters(text: str) -> None:
    assert analyze(text) == analyze(text.upper())


@given(text=st.text(alphabet=SPANISH_ALPHABET, max_size=120))
def test_analyze_output_is_folded_and_has_no_blank_tokens(text: str) -> None:
    tokens = analyze(text)
    assert tokens == [token for token in tokens if token.strip()]
    assert all(token == token.lower() for token in tokens)
