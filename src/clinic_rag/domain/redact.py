"""PII and secret redaction for logs, traces and audit data (D22).

Public clinic contacts are masked before the generic patterns run and restored
afterwards, so the assistant can still quote its own phone numbers and address
while cédulas, personal phones, e-mails and API keys never reach a log line.
"""

from __future__ import annotations

import re

PUBLIC_CONTACTS: tuple[str, ...] = (
    "+593 99 000 0100",
    "(04) 000-0100",
    "citas@ceibo-dental.example",
    "+593 99 000 0911",
)

# Public clinic addresses, not personal data, must survive redaction too.
_PUBLIC_EMAILS: tuple[str, ...] = ("privacidad@ceibo-dental.example",)

_CEDULA = re.compile(r"\b\d{10}\b")
_PHONE_INTERNATIONAL = re.compile(r"\+\d[\d\s().-]{6,}\d")
_PHONE_LANDLINE = re.compile(r"\(\d{1,4}\)[\s.-]?\d{3,4}[\s.-]?\d{4}")
_PHONE_LOCAL = re.compile(r"\b0\d{2}[\s.-]?\d{3}[\s.-]?\d{4}\b")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_API_KEY = re.compile(r"sk-[A-Za-z0-9_-]{16,}")
_BEARER = re.compile(r"Bearer\s+[A-Za-z0-9._~+/=-]+")

_MASK = "\x00contact\x00"


def _mask(text: str) -> tuple[str, list[str]]:
    preserved = list(PUBLIC_CONTACTS) + list(_PUBLIC_EMAILS)
    for index, contact in enumerate(preserved):
        text = text.replace(contact, f"{_MASK}{index}{_MASK}")
    return text, preserved


def _restore(text: str, preserved: list[str]) -> str:
    for index, contact in enumerate(preserved):
        text = text.replace(f"{_MASK}{index}{_MASK}", contact)
    return text


def redact(text: str) -> str:
    """Replace cédulas, phones, e-mails and secrets with typed placeholders."""
    masked, preserved = _mask(text)
    masked = _API_KEY.sub("[SECRET]", masked)
    masked = _BEARER.sub("[SECRET]", masked)
    masked = _EMAIL.sub("[EMAIL]", masked)
    masked = _PHONE_INTERNATIONAL.sub("[TELEFONO]", masked)
    masked = _PHONE_LANDLINE.sub("[TELEFONO]", masked)
    masked = _PHONE_LOCAL.sub("[TELEFONO]", masked)
    masked = _CEDULA.sub("[CEDULA]", masked)
    return _restore(masked, preserved)


def contains_secret(text: str) -> bool:
    """Return whether ``text`` carries an API key or bearer token."""
    return bool(_API_KEY.search(text) or _BEARER.search(text))
