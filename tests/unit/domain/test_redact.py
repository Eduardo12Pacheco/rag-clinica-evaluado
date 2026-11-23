"""Tests for PII and secret redaction."""

from __future__ import annotations

from clinic_rag.domain.redact import (
    PUBLIC_CONTACTS,
    contains_secret,
    redact,
)


def test_redacts_ten_digit_cedula() -> None:
    assert redact("Cédula 2812345678 registrada") == "Cédula [CEDULA] registrada"


def test_redacts_mobile_and_landline_phones() -> None:
    assert redact("Llame al +593 98 765 4321") == "Llame al [TELEFONO]"
    assert redact("Teléfono 0987654321") == "Teléfono [TELEFONO]"
    assert redact("Fijo (04) 555-1234") == "Fijo [TELEFONO]"


def test_redacts_emails() -> None:
    assert redact("Escriba a paciente.test@example.com") == "Escriba a [EMAIL]"


def test_redacts_api_keys_and_bearer_tokens() -> None:
    assert redact("key sk-abcdefghijklmnop1234") == "key [SECRET]"
    assert redact("Authorization: Bearer abc.def-123") == "Authorization: [SECRET]"
    assert redact("Bearer abc.def-123") == "[SECRET]"


def test_keeps_public_clinic_contacts() -> None:
    text = (
        "WhatsApp +593 99 000 0100, teléfono (04) 000-0100, "
        "correo citas@ceibo-dental.example, emergencias +593 99 000 0911."
    )
    assert redact(text) == text
    for contact in PUBLIC_CONTACTS:
        assert contact in redact(text)


def test_does_not_redact_iso_dates() -> None:
    assert redact("Fecha 2026-12-01T09:00:00-05:00") == "Fecha 2026-12-01T09:00:00-05:00"


def test_contains_secret() -> None:
    assert contains_secret("token sk-abcdefghijklmnop1234")
    assert contains_secret("Authorization: Bearer xyz")
    assert not contains_secret("Texto limpio con $25.00")
    assert not contains_secret("sk-corto")


def test_redact_leaves_clean_text_untouched() -> None:
    clean = "La limpieza dental cuesta $40.00 y dura 45 minutos."
    assert redact(clean) == clean
