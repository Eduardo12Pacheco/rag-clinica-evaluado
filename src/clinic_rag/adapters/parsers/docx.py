"""DOCX parser: stdlib zipfile plus defusedxml, no python-docx at runtime (D19)."""

from __future__ import annotations

import io
import zipfile

from defusedxml import ElementTree as DefusedET
from defusedxml.common import DefusedXmlException

from clinic_rag.adapters.parsers.base import (
    PARSER_VERSION,
    extract_headings,
    fallback_title,
)
from clinic_rag.domain.errors import FileTooLarge, ParseError
from clinic_rag.domain.models import ParsedDocument

MAX_DOCX_UNCOMPRESSED = 50 * 1024 * 1024
MAX_DOCX_ENTRIES = 2_000

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_DC = "{http://purl.org/dc/elements/1.1/}"
_HEADING_STYLES = {
    "title": 1,
    "heading1": 1,
    "heading2": 2,
    "heading3": 3,
    "heading4": 4,
    "heading5": 5,
    "heading6": 6,
    "titulo1": 1,
    "titulo2": 2,
    "titulo3": 3,
    "titulo4": 4,
    "titulo5": 5,
    "titulo6": 6,
}


def _check_archive(archive: zipfile.ZipFile, filename: str) -> None:
    infos = archive.infolist()
    if len(infos) > MAX_DOCX_ENTRIES:
        raise FileTooLarge(
            f"{filename}: {len(infos)} zip entries exceeds the {MAX_DOCX_ENTRIES} limit"
        )
    uncompressed = sum(info.file_size for info in infos)
    if uncompressed > MAX_DOCX_UNCOMPRESSED:
        raise FileTooLarge(
            f"{filename}: uncompressed size {uncompressed} exceeds {MAX_DOCX_UNCOMPRESSED}"
        )
    for info in infos:
        parts = info.filename.replace("\\", "/").split("/")
        if info.filename.startswith(("/", "\\")) or ".." in parts:
            raise ParseError(f"{filename}: unsafe zip entry {info.filename!r}")


def _parse_xml(payload: bytes, filename: str) -> DefusedET.Element:
    try:
        return DefusedET.fromstring(
            payload,
            forbid_dtd=True,
            forbid_entities=True,
            forbid_external=True,
        )
    except DefusedXmlException as exc:
        raise ParseError(f"{filename}: unsafe XML ({exc})") from exc
    except DefusedET.ParseError as exc:
        raise ParseError(f"{filename}: malformed XML ({exc})") from exc


def _paragraph_text(paragraph: DefusedET.Element) -> str:
    parts: list[str] = []
    for child in paragraph.iter():
        if child.tag == f"{_W}t":
            parts.append(child.text or "")
        elif child.tag == f"{_W}tab":
            parts.append("\t")
        elif child.tag in {f"{_W}br", f"{_W}cr"}:
            parts.append("\n")
    return "".join(parts)


def _paragraph_style(paragraph: DefusedET.Element) -> str:
    style = paragraph.find(f"{_W}pPr/{_W}pStyle")
    if style is None:
        return ""
    return str(style.get(f"{_W}val") or "")


def _has_numbering(paragraph: DefusedET.Element) -> bool:
    if paragraph.find(f"{_W}pPr/{_W}numPr") is not None:
        return True
    style = _paragraph_style(paragraph).replace(" ", "").replace("_", "").lower()
    return style.startswith("list") or style.startswith("lista")


def _table_rows(table: DefusedET.Element) -> list[str]:
    rows: list[str] = []
    for row in table.iter(f"{_W}tr"):
        cells: list[str] = []
        for cell in row.findall(f"{_W}tc"):
            paragraphs = [_paragraph_text(paragraph).strip() for paragraph in cell.iter(f"{_W}p")]
            text = " ".join(item for item in paragraphs if item).strip()
            cells.append(text)
        if cells:
            rows.append("| " + " | ".join(cells) + " |")
    return rows


def _heading_level(style: str) -> int:
    normalized = style.replace(" ", "").replace("_", "").lower()
    return _HEADING_STYLES.get(normalized, 0)


class DocxParser:
    """Read ``word/document.xml`` and convert paragraphs, lists and tables."""

    suffixes = (".docx",)
    source_type = "docx"
    version = PARSER_VERSION

    def parse(self, data: bytes, filename: str) -> ParsedDocument:
        try:
            archive = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile as exc:
            raise ParseError(f"{filename}: malformed DOCX") from exc
        with archive:
            _check_archive(archive, filename)
            try:
                body_xml = archive.read("word/document.xml")
            except KeyError as exc:
                raise ParseError(f"{filename}: missing word/document.xml") from exc
            root = _parse_xml(body_xml, filename)
            title = self._title(archive, filename)

        blocks: list[str] = []
        body = root.find(f"{_W}body")
        if body is None:
            raise ParseError(f"{filename}: missing document body")
        for child in body:
            if child.tag == f"{_W}p":
                text = _paragraph_text(child).strip()
                if not text:
                    continue
                level = _heading_level(_paragraph_style(child))
                if level:
                    blocks.append(f"{'#' * level} {text}")
                elif _has_numbering(child):
                    blocks.append(f"- {text}")
                else:
                    blocks.append(text)
            elif child.tag == f"{_W}tbl":
                blocks.extend(_table_rows(child))
        text = "\n\n".join(block for block in blocks if block).strip()
        if not title:
            headings = extract_headings(text)
            title = next((h.text for h in headings if h.level == 1), "") or fallback_title(filename)
        return ParsedDocument(
            doc_id=None,
            title=title,
            text=text,
            headings=extract_headings(text),
            metadata={"title": title, "classification": None, "doc_id": None},
            source_type=self.source_type,
        )

    @staticmethod
    def _title(archive: zipfile.ZipFile, filename: str) -> str:
        try:
            core = archive.read("docProps/core.xml")
        except KeyError:
            return ""
        try:
            root = _parse_xml(core, filename)
        except ParseError:
            return ""
        title = root.find(f"{_DC}title")
        return (title.text or "").strip() if title is not None else ""


__all__ = ["MAX_DOCX_ENTRIES", "MAX_DOCX_UNCOMPRESSED", "DocxParser"]
