"""Parser registry: suffix resolution and unsupported formats (S5)."""

from __future__ import annotations

import pytest

from clinic_rag.adapters.parsers.markdown import MarkdownParser
from clinic_rag.adapters.parsers.registry import SUPPORTED_SUFFIXES, ParserRegistry
from clinic_rag.domain.errors import ParseError


def test_registry_resolves_every_supported_suffix_case_insensitively() -> None:
    registry = ParserRegistry()
    parser = registry.for_filename("Nota.MD")

    assert isinstance(parser, MarkdownParser)
    for suffix in SUPPORTED_SUFFIXES:
        assert registry.for_filename(f"archivo{suffix.upper()}") is not None


def test_registry_rejects_unsupported_suffix() -> None:
    with pytest.raises(ParseError):
        ParserRegistry().for_filename("notas.txt")


def test_supported_suffixes_cover_the_documented_formats() -> None:
    assert set(SUPPORTED_SUFFIXES) == {".md", ".markdown", ".pdf", ".html", ".htm", ".docx"}
