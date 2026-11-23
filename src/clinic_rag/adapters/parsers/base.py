"""Parser base helpers: canonical text, heading spans and safe filenames (D19).

Every parser returns the same shape: canonical UTF-8 text with ``\\r\\n``
normalised to ``\\n``, NFC, BOM removed and the front matter stripped where the
format has one. Chunk offsets, page spans and heading spans all refer to that
canonical text.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Protocol

from clinic_rag.domain.models import Heading, ParsedDocument

PARSER_VERSION = "1"

_HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_NON_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def canonicalize(text: str) -> str:
    """Return NFC text with a BOM removed and CRLF normalised to LF."""
    normalized = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    return normalized.removeprefix("\ufeff")


def sanitize_filename(filename: str) -> str:
    """Return a path-traversal-free filename (``../../etc/passwd`` → ``etc-passwd``).

    Unsupported or exotic characters collapse to ``-``; the result can never
    escape a directory because every separator and dot run is folded. An empty
    result raises ``ValueError`` so callers surface a typed parse error.
    """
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
                end = offset + len(stripped.rstrip())
                headings.append(
                    Heading(
                        level=len(match.group(1)),
                        text=match.group(2).strip(),
                        start=offset,
                        end=end,
                    )
                )
        offset += len(line)
    return headings


def document_title_from_headings(text: str, headings: list[Heading]) -> str:
    """Return the first level-1 heading text, if any."""
    for heading in headings:
        if heading.level == 1:
            return heading.text
    del text
    return ""


class ParserPort(Protocol):
    """Structural contract implemented by every parser adapter."""

    @property
    def suffixes(self) -> tuple[str, ...]:
        """Lower-case suffixes handled by this parser."""
        ...

    @property
    def source_type(self) -> str:
        """Stable source type stored in the document row."""
        ...

    def parse(self, data: bytes, filename: str) -> ParsedDocument:
        """Return a parsed document whose offsets refer to ``text``."""
        ...


__all__ = [
    "PARSER_VERSION",
    "ParserPort",
    "canonicalize",
    "document_title_from_headings",
    "extract_headings",
    "fallback_title",
    "sanitize_filename",
]
