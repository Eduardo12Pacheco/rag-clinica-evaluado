"""Leak detector built from internal-document fingerprints (D10).

Two fingerprint families are derived from the internal documents and any value
that also appears in a public document is discarded:

* code fingerprints: phone numbers, e-mail addresses and ``ABC-123``-style codes;
* 8-gram fingerprints: folded word 8-grams of internal chunks.

The detector is pure and cheap to build; the retrieval service caches one per
index revision and the graph's ``finalize`` node uses it to block patient
answers that would echo internal material.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import StrEnum

from clinic_rag.domain.text import fold

_NGRAM = 8

_PHONE = re.compile(r"\+\d[\d\s().-]{5,}\d")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_CODE = re.compile(r"\b[A-Z]{3,}(?:-[A-Z0-9]{2,})+\b")
_WORD = re.compile(r"[^\W_]+")


class LeakKind(StrEnum):
    """Fingerprint family that produced a leak finding."""

    CODE = "code"
    NGRAM = "ngram"


@dataclass(frozen=True, slots=True)
class LeakFinding:
    """A matched internal fingerprint."""

    kind: LeakKind
    value: str


def _text_of(item: str | object) -> str:
    if isinstance(item, str):
        return item
    text = getattr(item, "text", None)
    return text if isinstance(text, str) else ""


def _folded_words(text: str) -> list[str]:
    return _WORD.findall(fold(text))


def _eight_grams(text: str) -> set[str]:
    words = _folded_words(text)
    return {" ".join(words[index : index + _NGRAM]) for index in range(len(words) - _NGRAM + 1)}


def _codes(text: str) -> set[tuple[LeakKind, str]]:
    codes: set[tuple[LeakKind, str]] = set()
    for phone in _PHONE.findall(text):
        digits = re.sub(r"\D", "", phone)
        if digits:
            codes.add((LeakKind.CODE, digits))
    for email in _EMAIL.findall(text):
        codes.add((LeakKind.CODE, fold(email)))
    for code in _CODE.findall(text):
        codes.add((LeakKind.CODE, code))
    return codes


class LeakDetector:
    """Detect internal phone numbers, codes and verbatim 8-grams in output."""

    def __init__(
        self,
        *,
        code_fingerprints: Iterable[str],
        ngram_fingerprints: Iterable[str],
    ) -> None:
        self._codes = frozenset(code_fingerprints)
        self._ngrams = frozenset(ngram_fingerprints)

    @classmethod
    def from_chunks(
        cls,
        internal: Sequence[str | object],
        public: Sequence[str | object],
    ) -> LeakDetector:
        """Build a detector from internal chunks, removing public-only overlap."""
        internal_texts = [_text_of(item) for item in internal]
        public_texts = [_text_of(item) for item in public]

        public_codes = {value for text in public_texts for _, value in _codes(text)}
        internal_codes = {value for text in internal_texts for _, value in _codes(text)}
        code_fingerprints = internal_codes - public_codes

        public_ngrams: set[str] = set()
        for text in public_texts:
            public_ngrams |= _eight_grams(text)
        internal_ngrams: set[str] = set()
        for text in internal_texts:
            internal_ngrams |= _eight_grams(text)
        ngram_fingerprints = internal_ngrams - public_ngrams

        return cls(
            code_fingerprints=code_fingerprints,
            ngram_fingerprints=ngram_fingerprints,
        )

    def check(self, text: str) -> LeakFinding | None:
        """Return the first internal fingerprint found in ``text``, if any."""
        if not text:
            return None

        for phone in _PHONE.findall(text):
            digits = re.sub(r"\D", "", phone)
            for fingerprint in self._codes:
                if fingerprint.isdigit() and fingerprint in digits:
                    return LeakFinding(kind=LeakKind.CODE, value=fingerprint)
        for email in _EMAIL.findall(text):
            if fold(email) in self._codes:
                return LeakFinding(kind=LeakKind.CODE, value=email)
        for code in _CODE.findall(text):
            if code in self._codes:
                return LeakFinding(kind=LeakKind.CODE, value=code)

        words = _folded_words(text)
        for index in range(len(words) - _NGRAM + 1):
            ngram = " ".join(words[index : index + _NGRAM])
            if ngram in self._ngrams:
                return LeakFinding(kind=LeakKind.NGRAM, value=ngram)
        return None
