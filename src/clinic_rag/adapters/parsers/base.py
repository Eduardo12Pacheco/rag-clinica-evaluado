"""Parser base helpers re-exported from the domain (D19).

The pure helpers live in :mod:`clinic_rag.domain.documents` so the application
service can use them without importing an adapter. Parsers import them from
here for historical symmetry with the module tree.
"""

from __future__ import annotations

from typing import Protocol

from clinic_rag.domain.documents import (
    canonicalize,
    document_title_from_headings,
    extract_headings,
    fallback_title,
    sanitize_filename,
)
from clinic_rag.domain.models import ParsedDocument

PARSER_VERSION = "1"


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
