"""HTML parser: metadata, structure conversion and noise removal (S5, S8)."""

from __future__ import annotations

from pathlib import Path

import clinic_rag
from clinic_rag.adapters.parsers.html import HtmlParser

SAMPLE_DATA_DIR = Path(clinic_rag.__file__).parent / "sample_data"


def _fixture(name: str) -> bytes:
    path: Path = SAMPLE_DATA_DIR / "formats" / name
    return path.read_bytes()


def test_meta_metadata_and_heading_structure() -> None:
    doc = HtmlParser().parse(_fixture("informacion-sedes.html"), "informacion-sedes.html")

    assert doc.doc_id == "informacion-sedes"
    assert doc.metadata["classification"] == "public"
    assert doc.title == "Horarios y sedes"
    assert doc.source_type == "html"
    assert any(h.level == 1 and h.text == "Horarios y sedes" for h in doc.headings)
    assert any(h.level == 2 and h.text == "Horarios de atención" for h in doc.headings)


def test_scripts_styles_and_frames_are_removed() -> None:
    doc = HtmlParser().parse(_fixture("informacion-sedes.html"), "informacion-sedes.html")

    assert "Atendemos de lunes a viernes de 08:00 a 19:00" in doc.text
    assert "alert(1)" not in doc.text
    assert "display: none" not in doc.text
    assert "font-family" not in doc.text


def test_lists_and_tables_become_text_blocks() -> None:
    doc = HtmlParser().parse(_fixture("informacion-sedes.html"), "informacion-sedes.html")

    assert "| Documento | Clasificación |" in doc.text
    assert any(line.startswith("- ") for line in doc.text.splitlines())


def test_iframe_object_and_template_are_removed() -> None:
    raw = (
        b"<html><head><title>Demo</title></head><body>"
        b"<h1>Demo</h1><p>Texto visible.</p>"
        b"<iframe src='https://evil.example'>frame</iframe>"
        b"<object data='x'>object</object>"
        b"<template>template</template>"
        b"</body></html>"
    )
    doc = HtmlParser().parse(raw, "demo.html")

    assert "Texto visible." in doc.text
    assert "frame" not in doc.text
    assert "object" not in doc.text
    assert "template" not in doc.text
