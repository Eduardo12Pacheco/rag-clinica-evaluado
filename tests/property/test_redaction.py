"""Property tests for redaction (S30)."""

from __future__ import annotations

import re

from hypothesis import given
from hypothesis import strategies as st

from clinic_rag.domain.redact import PUBLIC_CONTACTS, redact

TEN_DIGIT_RUN = re.compile(r"\b\d{10}\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
SECRET = re.compile(r"sk-[A-Za-z0-9_-]{16,}")


@given(text=st.text(max_size=300))
def test_redacted_output_never_contains_pii_shaped_values(text: str) -> None:
    output = redact(text)
    assert TEN_DIGIT_RUN.search(output) is None
    assert EMAIL.search(output) is None
    assert SECRET.search(output) is None
    assert "Bearer " not in output


@given(text=st.text(max_size=100), contact_index=st.integers(min_value=0, max_value=3))
def test_public_contacts_are_preserved(text: str, contact_index: int) -> None:
    contact = PUBLIC_CONTACTS[contact_index]
    source = f"{text}\n{contact}\n{text}"
    assert contact in redact(source)


@given(text=st.text(max_size=300))
def test_redaction_is_idempotent(text: str) -> None:
    once = redact(text)
    assert redact(once) == once
