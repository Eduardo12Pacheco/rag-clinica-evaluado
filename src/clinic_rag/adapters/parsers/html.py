"""HTML parser using BeautifulSoup's standard-library ``html.parser`` (D19)."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag
from bs4.element import Comment, NavigableString

from clinic_rag.adapters.parsers.base import (
    PARSER_VERSION,
    canonicalize,
    extract_headings,
    fallback_title,
)
from clinic_rag.domain.errors import ParseError
from clinic_rag.domain.models import ParsedDocument

_REMOVE = ("script", "style", "noscript", "iframe", "object", "embed", "template")
_HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
_CONTAINERS = {"html", "body", "div", "section", "article", "main", "nav", "header", "footer"}


def _squash(text: str) -> str:
    return " ".join(text.split())


def _table_rows(tag: Tag) -> list[str]:
    rows: list[str] = []
    for row in tag.find_all("tr"):
        cells = [_squash(cell.get_text(" ", strip=True)) for cell in row.find_all(["th", "td"])]
        if cells:
            rows.append("| " + " | ".join(cells) + " |")
    return rows


def _render_node(child: Tag) -> list[str]:
    name = child.name.lower()
    result: list[str] = []
    if name in _REMOVE:
        pass
    elif name in _HEADINGS:
        text = _squash(child.get_text(" ", strip=True))
        if text:
            result.append(f"{'#' * _HEADINGS[name]} {text}")
    elif name in {"p", "pre", "blockquote"}:
        text = _squash(child.get_text(" ", strip=True))
        if text:
            result.append(text)
    elif name in {"ul", "ol"}:
        for item in child.find_all("li", recursive=False):
            text = _squash(item.get_text(" ", strip=True))
            if text:
                result.append(f"- {text}")
    elif name == "table":
        result.extend(_table_rows(child))
    elif name in _CONTAINERS:
        result.extend(_render(child))
    else:
        text = _squash(child.get_text(" ", strip=True))
        if text:
            result.append(text)
    return result


def _render(node: Tag) -> list[str]:
    blocks: list[str] = []
    for child in node.children:
        if isinstance(child, Comment):
            continue
        if isinstance(child, NavigableString):
            text = _squash(str(child))
            if text:
                blocks.append(text)
        elif isinstance(child, Tag):
            blocks.extend(_render_node(child))
    return blocks


def _document_title(soup: BeautifulSoup, filename: str) -> str:
    if soup.title is not None:
        text = _squash(soup.title.get_text(" ", strip=True))
        if text:
            return text
    heading = soup.find("h1")
    if heading is not None:
        text = _squash(heading.get_text(" ", strip=True))
        if text:
            return text
    return fallback_title(filename)


class HtmlParser:
    """Convert HTML into Markdown-ish canonical text with metadata."""

    suffixes = (".html", ".htm")
    source_type = "html"
    version = PARSER_VERSION

    def parse(self, data: bytes, filename: str) -> ParsedDocument:
        try:
            raw = data.decode("utf-8")
        except UnicodeDecodeError:
            try:
                raw = data.decode("latin-1")
            except UnicodeDecodeError as exc:  # pragma: no cover - latin-1 is total
                raise ParseError(f"{filename}: cannot decode HTML") from exc
        soup = BeautifulSoup(canonicalize(raw), "html.parser")
        for tag in soup(_REMOVE):
            tag.decompose()
        title = _document_title(soup, filename)
        root = soup.body or soup
        blocks = [_squash(block) for block in _render(root)]
        text = "\n\n".join(block for block in blocks if block).strip()
        metadata = self._metadata(soup)
        return ParsedDocument(
            doc_id=str(metadata["doc_id"]) if metadata.get("doc_id") else None,
            title=title,
            text=text,
            headings=extract_headings(text),
            metadata={
                "title": title,
                "classification": metadata.get("classification"),
                "doc_id": metadata.get("doc_id"),
            },
            source_type=self.source_type,
        )

    @staticmethod
    def _metadata(soup: BeautifulSoup) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, field in (("classification", "classification"), ("doc-id", "doc_id")):
            tag = soup.find("meta", attrs={"name": key})
            if isinstance(tag, Tag):
                content = tag.get("content")
                if content:
                    result[field] = str(content).strip()
        return result


__all__ = ["HtmlParser"]
