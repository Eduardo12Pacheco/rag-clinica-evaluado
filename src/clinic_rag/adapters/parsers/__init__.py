"""Document parsers for Markdown, PDF, HTML and DOCX (S5)."""

from clinic_rag.adapters.parsers.base import (
    PARSER_VERSION,
    ParserPort,
    canonicalize,
    extract_headings,
    sanitize_filename,
)
from clinic_rag.adapters.parsers.docx import DocxParser
from clinic_rag.adapters.parsers.html import HtmlParser
from clinic_rag.adapters.parsers.markdown import MarkdownParser
from clinic_rag.adapters.parsers.pdf import PdfParser
from clinic_rag.adapters.parsers.registry import SUPPORTED_SUFFIXES, ParserRegistry

__all__ = [
    "PARSER_VERSION",
    "SUPPORTED_SUFFIXES",
    "DocxParser",
    "HtmlParser",
    "MarkdownParser",
    "ParserPort",
    "ParserRegistry",
    "PdfParser",
    "canonicalize",
    "extract_headings",
    "sanitize_filename",
]
