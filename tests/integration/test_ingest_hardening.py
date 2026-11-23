"""Ingestion hardening: size limits, zip safety, XML entities and batch isolation (S8)."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import ClassVar

import pytest

from clinic_rag.adapters.parsers import pdf as pdf_module
from clinic_rag.adapters.parsers.base import sanitize_filename
from clinic_rag.adapters.parsers.docx import DocxParser
from clinic_rag.domain.errors import FileTooLarge, ParseError

CONTENT_TYPES = """<?xml version="1.0"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/xml"/>
</Types>"""

DOCUMENT = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body><w:p><w:r><w:t>Hola mundo</w:t></w:r></w:p></w:body>
</w:document>"""


def _docx_bytes(document_xml: str = DOCUMENT, extra: dict[str, bytes] | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("word/document.xml", document_xml)
        for name, payload in (extra or {}).items():
            archive.writestr(name, payload)
    return buffer.getvalue()


def test_file_over_twenty_megabytes_is_rejected(ingest_harness) -> None:
    payload = b"# Grande\n\n" + b"x" * (20 * 1024 * 1024)
    with pytest.raises(FileTooLarge):
        ingest_harness.service.ingest_bytes(payload, "grande.md")


def test_pdf_over_five_hundred_pages_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakePage:
        def extract_text(self) -> str:
            return "texto"

    class FakeReader:
        is_encrypted = False
        pages: ClassVar[list[FakePage]] = [FakePage()]

    monkeypatch.setattr(pdf_module, "PdfReader", lambda _stream: FakeReader())
    monkeypatch.setattr(pdf_module, "MAX_PDF_PAGES", 0)
    with pytest.raises(FileTooLarge):
        pdf_module.PdfParser().parse(b"%PDF-fake", "fake.pdf")


def test_zip_with_path_traversal_entry_is_rejected() -> None:
    data = _docx_bytes(extra={"../evil": b"payload"})
    with pytest.raises(ParseError):
        DocxParser().parse(data, "traversal.docx")


def test_zip_bomb_is_rejected_before_reading() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", DOCUMENT)
        archive.writestr("padding.bin", b"\0" * (51 * 1024 * 1024))
    with pytest.raises(FileTooLarge):
        DocxParser().parse(buffer.getvalue(), "bomb.docx")


def test_xml_with_external_entity_is_rejected() -> None:
    poisoned = """<?xml version="1.0"?>
<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body><w:p><w:r><w:t>&xxe;</w:t></w:r></w:p></w:body>
</w:document>"""
    with pytest.raises(ParseError):
        DocxParser().parse(_docx_bytes(poisoned), "xxe.docx")


def test_unsafe_filename_is_sanitized() -> None:
    assert sanitize_filename("../../etc/passwd") == "etc-passwd"
    assert "/" not in sanitize_filename("a/b/c.md")
    assert ".." not in sanitize_filename("..\\..\\x.md")


def test_one_failure_does_not_abort_the_batch(ingest_harness, tmp_path: Path) -> None:
    harness = ingest_harness
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "bueno.md").write_text("# Bueno\n\nTexto.\n", encoding="utf-8")
    (corpus / "malo.txt").write_text("no soportado", encoding="utf-8")

    report = harness.service.ingest_path(corpus)

    assert report.added == 1
    assert report.failed == 1
    assert report.warnings
    assert harness.store.get_document("bueno") is not None


def test_embedding_failure_leaves_no_partial_document(ingest_harness, tmp_path: Path) -> None:
    harness = ingest_harness
    harness.embeddings.fail_after = 0
    path = tmp_path / "fallo-embedding.md"
    path.write_bytes(b"# Fallo\n\nTexto valido.\n")

    report = harness.service.ingest_path(path)

    assert report.failed == 1
    assert harness.store.get_document("fallo-embedding") is None
