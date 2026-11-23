"""PDF parser: text extraction, accents and page spans (S5)."""

from __future__ import annotations

from pathlib import Path

import clinic_rag
from clinic_rag.adapters.parsers.pdf import PdfParser
from clinic_rag.domain.models import PageSpan

SAMPLE_DATA_DIR = Path(clinic_rag.__file__).parent / "sample_data"


def _fixture(name: str) -> bytes:
    path: Path = SAMPLE_DATA_DIR / "formats" / name
    return path.read_bytes()


def test_extracts_spanish_text_and_prices() -> None:
    doc = PdfParser().parse(_fixture("lista-de-precios.pdf"), "lista-de-precios.pdf")

    assert doc.source_type == "pdf"
    assert doc.title == "Servicios y precios"
    assert "Limpieza dental" in doc.text
    assert "$40.00" in doc.text
    assert any(char in doc.text for char in "áéíóúñÁÉÍÓÚÑ")


def test_multi_page_document_has_page_spans_over_canonical_text() -> None:
    doc = PdfParser().parse(_fixture("lista-de-precios.pdf"), "lista-de-precios.pdf")

    assert len(doc.pages) >= 2
    assert all(isinstance(span, PageSpan) for span in doc.pages)
    for index, span in enumerate(doc.pages):
        assert span.page == index
        assert span.start < span.end
        assert doc.text[span.start : span.end].strip()


def test_missing_metadata_falls_back_to_first_line_title() -> None:
    doc = PdfParser().parse(_fixture("cuidados-post-extraccion.pdf"), "cuidados.pdf")

    assert doc.title == "Cuidados después de una extracción"
