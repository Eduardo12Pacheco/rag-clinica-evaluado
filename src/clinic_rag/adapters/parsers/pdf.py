"""PDF parser backed by pypdf (BSD-3), recording page spans (D19)."""

from __future__ import annotations

import io
import re
from typing import Any

from pypdf import PdfReader

from clinic_rag.adapters.parsers.base import (
    PARSER_VERSION,
    canonicalize,
    extract_headings,
    fallback_title,
)
from clinic_rag.domain.errors import FileTooLarge, ParseError
from clinic_rag.domain.models import PageSpan, ParsedDocument

MAX_PDF_PAGES = 500
_MANY_NEWLINES = re.compile(r"\n{3,}")


class PdfParser:
    """Extract per-page text and join it with blank lines into canonical text."""

    suffixes = (".pdf",)
    source_type = "pdf"
    version = PARSER_VERSION

    def parse(self, data: bytes, filename: str) -> ParsedDocument:
        try:
            reader = PdfReader(io.BytesIO(data))
        except Exception as exc:  # pypdf raises several low-level exception types
            raise ParseError(f"{filename}: malformed PDF ({exc})") from exc
        if reader.is_encrypted:
            raise ParseError(f"{filename}: encrypted PDFs are not supported")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise FileTooLarge(
                f"{filename}: {len(reader.pages)} pages exceeds the {MAX_PDF_PAGES}-page limit"
            )

        parts: list[str] = []
        pages: list[PageSpan] = []
        offset = 0
        for index, page in enumerate(reader.pages):
            try:
                page_text = canonicalize(page.extract_text() or "")
            except Exception as exc:  # pragma: no cover - defensive against pypdf internals
                raise ParseError(f"{filename}: cannot extract page {index + 1}") from exc
            page_text = _MANY_NEWLINES.sub("\n\n", page_text).strip()
            if not page_text:
                continue
            if parts:
                offset += 2
            start = offset
            parts.append(page_text)
            offset += len(page_text)
            pages.append(PageSpan(page=index, start=start, end=offset))

        text = "\n\n".join(parts)
        metadata = self._metadata(reader, filename)
        title = str(metadata.get("title") or "").strip() or self._first_line(text)
        if not title:
            title = fallback_title(filename)
        return ParsedDocument(
            doc_id=None,
            title=title,
            text=text,
            headings=extract_headings(text),
            pages=pages,
            metadata={
                "title": title,
                "author": metadata.get("author"),
                "pages": len(reader.pages),
                "classification": None,
                "doc_id": None,
            },
            source_type=self.source_type,
        )

    @staticmethod
    def _metadata(reader: PdfReader, filename: str) -> dict[str, Any]:
        try:
            raw: Any = reader.metadata or {}
        except Exception:  # pragma: no cover - malformed metadata objects
            return {}
        result: dict[str, Any] = {}
        for key, target in (("/Title", "title"), ("/Author", "author")):
            value = raw.get(key)
            if value is not None:
                result[target] = str(value)
        del filename
        return result

    @staticmethod
    def _first_line(text: str) -> str:
        for line in text.splitlines():
            stripped = line.strip()
            if stripped:
                return stripped
        return ""


__all__ = ["MAX_PDF_PAGES", "PdfParser"]
