"""Parser registry keyed by suffix (S5)."""

from __future__ import annotations

from pathlib import Path

from clinic_rag.adapters.parsers.base import ParserPort, sanitize_filename
from clinic_rag.adapters.parsers.docx import DocxParser
from clinic_rag.adapters.parsers.html import HtmlParser
from clinic_rag.adapters.parsers.markdown import MarkdownParser
from clinic_rag.adapters.parsers.pdf import PdfParser
from clinic_rag.domain.errors import ParseError

SUPPORTED_SUFFIXES: tuple[str, ...] = (".md", ".markdown", ".pdf", ".html", ".htm", ".docx")


class ParserRegistry:
    """Map a filename suffix to the parser that understands it."""

    def __init__(self, parsers: tuple[ParserPort, ...] | None = None) -> None:
        built = parsers or (MarkdownParser(), PdfParser(), HtmlParser(), DocxParser())
        self._by_suffix: dict[str, ParserPort] = {}
        for parser in built:
            for suffix in parser.suffixes:
                self._by_suffix[suffix.lower()] = parser

    def for_filename(self, filename: str) -> ParserPort:
        """Return the parser for ``filename`` or raise ``ParseError``."""
        try:
            clean = sanitize_filename(filename)
        except ValueError as exc:
            raise ParseError(str(exc)) from exc
        suffix = Path(clean).suffix.lower()
        parser = self._by_suffix.get(suffix)
        if parser is None:
            supported = ", ".join(SUPPORTED_SUFFIXES)
            raise ParseError(
                f"{filename}: unsupported format {suffix or '<none>'}; use {supported}"
            )
        return parser

    @property
    def suffixes(self) -> tuple[str, ...]:
        """Return every suffix the registry understands."""
        return tuple(sorted(self._by_suffix))


__all__ = ["SUPPORTED_SUFFIXES", "ParserRegistry"]
