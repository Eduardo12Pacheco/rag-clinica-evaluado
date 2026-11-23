"""Deterministic multi-format fixtures used by the parser tests (S5, T4)."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from docx import Document
from pypdf import PdfReader

import clinic_rag

ROOT = Path(__file__).resolve().parents[2]
FORMATS = Path(clinic_rag.__file__).parent / "sample_data" / "formats"
PDFS = ["lista-de-precios.pdf", "guia-de-seguros.pdf", "cuidados-post-extraccion.pdf"]


def _plain(path: Path) -> str:
    return re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))


def test_generator_check_passes() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/gen_format_fixtures.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("filename", PDFS)
def test_pdf_has_extractable_spanish_text(filename: str) -> None:
    reader = PdfReader(str(FORMATS / filename))
    assert len(reader.pages) >= 1
    text = " ".join(page.extract_text() or "" for page in reader.pages)
    normalized = " ".join(text.split())
    assert "clínica" in normalized.lower()
    assert any(char in normalized for char in "áéíóúñÁÉÍÓÚÑ")
    assert any(word in normalized.lower() for word in ("extracción", "endodoncia", "seguros"))


def test_pdf_metadata_is_invariant() -> None:
    reader = PdfReader(str(FORMATS / PDFS[0]))
    metadata = reader.metadata
    assert metadata is not None
    assert metadata.get("/Title") == "Servicios y precios"
    assert metadata.get("/Author") == "Clínica Dental Ceibo"
    assert "/CreationDate" in metadata


def test_html_contains_noise_that_parsers_must_strip() -> None:
    raw = (FORMATS / "informacion-sedes.html").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" in raw
    assert "<style>" in raw
    soup = BeautifulSoup(raw, "html.parser")
    text = soup.get_text(" ", strip=True)
    assert "Horarios y sedes" in text
    assert "alert(1)" not in text
    assert "display: none" not in text
    assert soup.find("table") is not None
    assert soup.find("ul") is not None


def test_docx_has_headings_table_and_bullets() -> None:
    document = Document(str(FORMATS / "valoracion-ortodoncia.docx"))
    styles = {paragraph.style.name for paragraph in document.paragraphs}
    assert "Heading 1" in styles
    assert "Heading 2" in styles
    assert "List Bullet" in styles
    assert len(document.tables) == 1
    assert document.core_properties.title == "Preguntas sobre ortodoncia"
    assert document.core_properties.created is not None
    assert document.core_properties.created.year == 2026
    assert document.core_properties.created.month == 11
