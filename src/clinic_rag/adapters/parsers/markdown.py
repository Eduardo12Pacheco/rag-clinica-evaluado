"""Markdown parser with validated YAML front matter (S5, S6)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from clinic_rag.adapters.parsers.base import (
    PARSER_VERSION,
    canonicalize,
    document_title_from_headings,
    extract_headings,
    fallback_title,
)
from clinic_rag.domain.errors import ClinicalDataRejected, FrontMatterError, ParseError
from clinic_rag.domain.ids import slugify
from clinic_rag.domain.models import Classification, ParsedDocument

_FRONT_MATTER = re.compile(r"^---\n(.*?)\n---[ \t]*(?:\n|$)", re.DOTALL)
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class FrontMatter(BaseModel):
    """Validated subset of the Markdown front matter schema (S6)."""

    model_config = ConfigDict(frozen=True, extra="allow")

    id: str | None = None
    title: str | None = None
    classification: str | None = None
    version: int | None = None
    updated: str | None = None
    tags: list[str] = []
    lang: str | None = None

    @field_validator("id")
    @classmethod
    def _slug_id(cls, value: str | None) -> str | None:
        if value is not None and not _SLUG.fullmatch(value):
            raise ValueError("front matter id must be a lower-case slug")
        return value

    @field_validator("title")
    @classmethod
    def _non_empty_title(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("front matter title must not be empty")
        return value

    @field_validator("updated", mode="before")
    @classmethod
    def _stringify_updated(cls, value: Any) -> Any:
        if value is not None and not isinstance(value, str):
            return value.isoformat() if hasattr(value, "isoformat") else str(value)
        return value


def validate_classification(value: str | None) -> Classification | None:
    """Validate a classification string; ``clinical`` is explicitly rejected (S6)."""
    if value is None:
        return None
    normalized = value.strip().lower()
    if normalized == "clinical":
        raise ClinicalDataRejected(
            "clinical (P3) data is out of scope: this repository never stores patient records"
        )
    if normalized not in {item.value for item in Classification}:
        raise FrontMatterError(f"unknown classification {value!r}; expected 'public' or 'internal'")
    return Classification(normalized)


def parse_front_matter(text: str) -> tuple[FrontMatter | None, str]:
    """Return ``(front matter, body)``; a document without front matter is accepted."""
    match = _FRONT_MATTER.match(text)
    if match is None:
        return None, text
    raw = match.group(1)
    try:
        loaded = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise FrontMatterError(f"invalid YAML front matter: {exc}") from exc
    if loaded is None:
        loaded = {}
    if not isinstance(loaded, dict):
        raise FrontMatterError("front matter must be a YAML mapping")
    try:
        front = FrontMatter.model_validate(loaded)
    except ValidationError as exc:
        raise FrontMatterError(f"invalid front matter: {exc}") from exc
    validate_classification(front.classification)
    body = text[match.end() :]
    if body.startswith("\n"):
        body = body[1:]
    return front, body


class MarkdownParser:
    """Parse Markdown into canonical text plus front-matter metadata."""

    suffixes = (".md", ".markdown")
    source_type = "markdown"
    version = PARSER_VERSION

    def parse(self, data: bytes, filename: str) -> ParsedDocument:
        try:
            raw = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ParseError(f"{filename}: not valid UTF-8") from exc
        text = canonicalize(raw)
        front, body = parse_front_matter(text)
        headings = extract_headings(body)
        classification = (
            validate_classification(front.classification) if front is not None else None
        )
        title = (
            front.title
            if front is not None and front.title
            else document_title_from_headings(body, headings)
        )
        if not title:
            title = fallback_title(filename)
        front_dict: dict[str, Any] = front.model_dump(mode="json") if front is not None else {}
        metadata: dict[str, Any] = {
            "has_front_matter": front is not None,
            "front_matter": front_dict,
            "classification": classification.value if classification else None,
            "doc_id": front.id if front is not None else None,
            "title": title,
        }
        doc_id = front.id if front is not None and front.id else None
        return ParsedDocument(
            doc_id=doc_id,
            title=title,
            text=body.strip(),
            headings=extract_headings(body.strip()),
            metadata=metadata,
            source_type=self.source_type,
        )


def doc_id_from_filename(filename: str) -> str:
    """Return the fallback document id used when front matter has no ``id``."""
    return slugify(Path(filename).stem)


__all__ = [
    "FrontMatter",
    "MarkdownParser",
    "doc_id_from_filename",
    "parse_front_matter",
    "validate_classification",
]
