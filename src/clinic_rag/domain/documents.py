"""Pure document helpers shared by parsers and the ingestion use case (D19, S6).

These helpers are I/O-free: canonicalisation, filename sanitisation, heading
extraction and classification validation. Adapters (parsers, YAML sidecars) and
the application service all reuse the same implementation so a document cannot
be classified or canonicalised differently by two code paths.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from clinic_rag.domain.errors import ClinicalDataRejected, FrontMatterError
from clinic_rag.domain.models import Classification, Heading

_HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_NON_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def canonicalize(text: str) -> str:
    """Return NFC text with a BOM removed and CRLF normalised to LF."""
    normalized = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    return normalized.removeprefix("\ufeff")


def sanitize_filename(filename: str) -> str:
    """Return a path-traversal-free filename (``../../etc/passwd`` → ``etc-passwd``)."""
    candidate = filename.replace("\\", "/").replace("/", "-")
    candidate = _NON_SAFE.sub("-", candidate)
    candidate = re.sub(r"[-.]{2,}", "-", candidate).strip("-.")
    if not candidate:
        raise ValueError(f"unsafe filename: {filename!r}")
    return candidate


def fallback_title(filename: str) -> str:
    """Return a readable title from a filename stem."""
    stem = Path(sanitize_filename(filename)).stem
    words = re.sub(r"[-_]+", " ", stem).strip()
    return words[:1].upper() + words[1:] if words else "Documento"


def extract_headings(text: str) -> list[Heading]:
    """Return ATX heading spans at levels 1-6 outside fenced code blocks."""
    headings: list[Heading] = []
    in_fence = False
    fence_char = ""
    offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.rstrip("\n")
        fence = _FENCE.match(stripped)
        if fence is not None:
            marker = fence.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
            elif marker[0] == fence_char:
                in_fence = False
        elif not in_fence:
            match = _HEADING.match(stripped)
            if match is not None:
                offset_end = offset + len(stripped.rstrip())
                headings.append(
                    Heading(
                        level=len(match.group(1)),
                        text=match.group(2).strip(),
                        start=offset,
                        end=offset_end,
                    )
                )
        offset += len(line)
    return headings


def document_title_from_headings(text: str, headings: list[Heading]) -> str:
    """Return the first level-1 heading text, if any."""
    del text
    for heading in headings:
        if heading.level == 1:
            return heading.text
    return ""


def validate_classification(value: str | None) -> Classification | None:
    """Validate a classification string; ``clinical`` is explicitly rejected (S6)."""
    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized == "clinical":
        raise ClinicalDataRejected(
            "clinical (P3) data is out of scope: this repository never stores patient records"
        )
    if normalized not in {item.value for item in Classification}:
        raise FrontMatterError(f"unknown classification {value!r}; expected 'public' or 'internal'")
    return Classification(normalized)


__all__ = [
    "canonicalize",
    "document_title_from_headings",
    "extract_headings",
    "fallback_title",
    "sanitize_filename",
    "validate_classification",
]
