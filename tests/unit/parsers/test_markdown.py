"""Markdown parser: front matter, canonical text and heading spans (S5, S6)."""

from __future__ import annotations

import pytest

from clinic_rag.adapters.parsers.markdown import MarkdownParser
from clinic_rag.domain.errors import ClinicalDataRejected, FrontMatterError

VALID = """---
id: nota-demo
title: Nota demo
version: 2
updated: 2026-11-22
classification: public
tags: [demo, parser]
lang: es
---

# Nota demo

Texto de introducción con acentos: limpieza, canje y precios.

## Detalle

Contenido del detalle con `$40.00`.
"""


def test_parses_front_matter_and_body() -> None:
    doc = MarkdownParser().parse(VALID.encode("utf-8"), "nota-demo.md")

    assert doc.doc_id == "nota-demo"
    assert doc.title == "Nota demo"
    assert doc.source_type == "markdown"
    assert doc.metadata["has_front_matter"] is True
    assert doc.metadata["front_matter"]["classification"] == "public"
    assert doc.metadata["front_matter"]["version"] == 2
    assert doc.metadata["classification"] == "public"
    assert not doc.text.startswith("---")
    assert doc.text.startswith("# Nota demo")


def test_heading_spans_cover_the_heading_lines() -> None:
    doc = MarkdownParser().parse(VALID.encode("utf-8"), "nota-demo.md")

    assert [(heading.level, heading.text) for heading in doc.headings] == [
        (1, "Nota demo"),
        (2, "Detalle"),
    ]
    for heading in doc.headings:
        assert doc.text[heading.start : heading.end] == (f"{'#' * heading.level} {heading.text}")


def test_missing_classification_is_reported_not_invented() -> None:
    raw = "---\nid: sin-clase\ntitle: Sin clase\n---\n\n# Sin clase\n\nTexto.\n"
    doc = MarkdownParser().parse(raw.encode("utf-8"), "sin-clase.md")

    assert doc.metadata["has_front_matter"] is True
    assert doc.metadata["classification"] is None
    assert doc.metadata["front_matter"].get("classification") is None


def test_no_front_matter_still_parses_body() -> None:
    doc = MarkdownParser().parse(b"# Solo cuerpo\n\nTexto.\n", "solo.md")

    assert doc.metadata["has_front_matter"] is False
    assert doc.doc_id is None
    assert doc.title == "Solo cuerpo"
    assert doc.text == "# Solo cuerpo\n\nTexto."


def test_clinical_classification_is_rejected() -> None:
    raw = "---\nid: clinico\ntitle: Clinico\nclassification: clinical\n---\n\n# Clinico\n"
    with pytest.raises(ClinicalDataRejected):
        MarkdownParser().parse(raw.encode("utf-8"), "clinico.md")


def test_unknown_classification_is_rejected() -> None:
    raw = "---\nid: raro\ntitle: Raro\nclassification: secreto\n---\n\n# Raro\n"
    with pytest.raises(FrontMatterError):
        MarkdownParser().parse(raw.encode("utf-8"), "raro.md")


def test_malformed_yaml_is_rejected() -> None:
    raw = "---\nid: [unclosed\n---\n\n# Roto\n"
    with pytest.raises(FrontMatterError):
        MarkdownParser().parse(raw.encode("utf-8"), "roto.md")


def test_crlf_and_bom_are_canonicalised() -> None:
    raw = b"\xef\xbb\xbf# Titulo\r\n\r\nLinea con acentos: canci\xc3\xb3n.\r\n"
    doc = MarkdownParser().parse(raw, "crlf.md")

    assert doc.text == "# Titulo\n\nLinea con acentos: canción."
    assert "\r" not in doc.text
