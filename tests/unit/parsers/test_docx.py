"""DOCX parser: headings, lists and tables through defusedxml (S5, S8)."""

from __future__ import annotations

from pathlib import Path

import clinic_rag
from clinic_rag.adapters.parsers.docx import DocxParser

SAMPLE_DATA_DIR = Path(clinic_rag.__file__).parent / "sample_data"


def _fixture(name: str) -> bytes:
    path: Path = SAMPLE_DATA_DIR / "formats" / name
    return path.read_bytes()


def test_headings_become_atx_and_title_comes_from_core_properties() -> None:
    doc = DocxParser().parse(_fixture("valoracion-ortodoncia.docx"), "valoracion.docx")

    assert doc.source_type == "docx"
    assert doc.title == "Preguntas sobre ortodoncia"
    assert "# Preguntas sobre ortodoncia" in doc.text
    assert "## Valoración inicial" in doc.text
    assert "#" * 1 in [f"{'#' * h.level}" for h in doc.headings]
    assert [(h.level, h.text) for h in doc.headings] == [
        (1, "Preguntas sobre ortodoncia"),
        (2, "Valoración inicial"),
        (2, "Seguimiento y cuidados"),
        (2, "Especialista y sede"),
    ]


def test_bullets_and_tables_become_text() -> None:
    doc = DocxParser().parse(_fixture("valoracion-ortodoncia.docx"), "valoracion.docx")

    assert "Secciones incluidas en este documento:" in doc.text
    assert "- Valoración inicial" in doc.text
    assert "| Documento | Clasificación |" in doc.text
    assert "| Preguntas sobre ortodoncia | Público |" in doc.text
