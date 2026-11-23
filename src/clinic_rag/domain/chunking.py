"""Chunking strategies (D8, S10, S11).

Three strategies implement the same ``ChunkingStrategy`` protocol:

* ``fixed`` splits by a character budget, breaking on whitespace when possible.
* ``recursive`` splits on a separator hierarchy and merges pieces back up to the
  budget.
* ``markdown`` splits on ATX headings (levels 1-3) outside fenced code and
  delegates oversized sections to the recursive strategy.

Every draft is a span over the canonical text: ``canonical[start:end] == text``
with surrounding whitespace excluded, chunks are ordered, deterministic and
cover every non-whitespace character. Those invariants are property-tested.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Protocol, Self

from pydantic import BaseModel, ConfigDict, model_validator

from clinic_rag.domain.models import ChunkDraft, Heading, ParsedDocument

#: Smallest accepted chunk size in characters.
MIN_CHUNK_SIZE = 50
#: When breaking a fixed-size chunk, prefer a whitespace after this fraction.
_END_BREAK_RATIO = 0.8
#: Separator hierarchy used by the recursive strategy (D8).
SEPARATORS: tuple[str, ...] = ("\n\n", "\n", ". ", "; ", ", ", " ")
_HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_MAX_HEADING_LEVEL = 3


class ChunkerConfig(BaseModel):
    """Validated configuration of one chunking strategy."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    strategy: str
    size: int
    overlap: int = 0
    min_size: int = 0
    context_header: bool = True

    @model_validator(mode="after")
    def _validate(self) -> Self:
        if self.strategy not in {"fixed", "recursive", "markdown"}:
            raise ValueError(f"unknown chunking strategy: {self.strategy!r}")
        if self.size < MIN_CHUNK_SIZE:
            raise ValueError(f"chunk size must be >= {MIN_CHUNK_SIZE}: {self.size}")
        if not 0 <= self.overlap < self.size:
            raise ValueError(f"overlap must be in [0, size): {self.overlap}")
        if self.min_size < 0:
            raise ValueError(f"min_size must be >= 0: {self.min_size}")
        return self

    @property
    def config_id(self) -> str:
        """Return the stable id used by experiments and reports."""
        if self.strategy == "markdown":
            return f"markdown_{self.size}"
        if self.overlap:
            return f"{self.strategy}_{self.size}_{self.overlap}"
        return f"{self.strategy}_{self.size}"


class ChunkingStrategy(Protocol):
    """Strategy interface consumed by the ingestion pipeline."""

    config: ChunkerConfig

    @property
    def config_id(self) -> str:
        """Return the stable configuration id."""
        ...

    def chunk(self, doc: ParsedDocument) -> list[ChunkDraft]:
        """Split ``doc.text`` into ordered, non-empty chunk drafts."""
        ...


def make_chunker(config_id: str) -> ChunkingStrategy:
    """Build a chunker from an id such as ``fixed_400_80`` or ``markdown_600``."""
    match = re.fullmatch(r"(fixed|recursive|markdown)_(\d+)(?:_(\d+))?", config_id)
    if match is None:
        raise ValueError(f"unknown chunker id: {config_id!r}")
    strategy, size_text, overlap_text = match.groups()
    size = int(size_text)
    overlap = int(overlap_text) if overlap_text else 0
    min_size = size // 4 if strategy == "markdown" else 0
    config = ChunkerConfig(strategy=strategy, size=size, overlap=overlap, min_size=min_size)
    if config.config_id != config_id:
        raise ValueError(f"unknown chunker id: {config_id!r}")
    return _build(config)


def _build(config: ChunkerConfig) -> ChunkingStrategy:
    if config.strategy == "fixed":
        return FixedSizeChunker(config)
    if config.strategy == "recursive":
        return RecursiveChunker(config)
    return MarkdownHeaderChunker(config)


def index_text_for(
    title: str,
    heading_path: Sequence[str],
    text: str,
    *,
    context_header: bool = True,
) -> str:
    """Return the text embedded and indexed for a chunk (D8)."""
    if not context_header:
        return text
    parts = [part for part in heading_path if part]
    if parts:
        return f"{title} › {' › '.join(parts)}\n{text}"  # noqa: RUF001 - separator is part of D8
    return f"{title}\n{text}"


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    """Shrink a span so it neither starts nor ends with whitespace."""
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def heading_path_at(headings: Sequence[Heading], position: int) -> tuple[str, ...]:
    """Return the heading stack active at ``position`` in the canonical text."""
    stack: list[Heading] = []
    for heading in sorted(headings, key=lambda item: item.start):
        if heading.start > position:
            break
        while stack and stack[-1].level >= heading.level:
            stack.pop()
        stack.append(heading)
    return tuple(item.text for item in stack)


class _ConfiguredChunker:
    """Shared configuration and identity for the concrete strategies."""

    def __init__(self, config: ChunkerConfig) -> None:
        self.config = config

    @property
    def config_id(self) -> str:
        """Return the stable configuration id."""
        return self.config.config_id

    def _draft(
        self,
        text: str,
        start: int,
        end: int,
        heading_path: tuple[str, ...],
    ) -> ChunkDraft | None:
        start, end = _trim(text, start, end)
        if start >= end:
            return None
        return ChunkDraft(
            start=start,
            end=end,
            text=text[start:end],
            heading_path=heading_path,
        )


class FixedSizeChunker(_ConfiguredChunker):
    """Character-budget chunker that prefers whitespace boundaries."""

    def chunk(self, doc: ParsedDocument) -> list[ChunkDraft]:
        text = doc.text
        length = len(text)
        chunks: list[ChunkDraft] = []
        start = 0
        while start < length:
            end = min(start + self.config.size, length)
            if end < length:
                end = self._break_at_whitespace(text, start, end)
            draft = self._draft(text, start, end, heading_path_at(doc.headings, start))
            if draft is not None:
                chunks.append(draft)
            if end >= length:
                break
            start = self._next_start(text, start, end)
        return chunks

    def _break_at_whitespace(self, text: str, start: int, end: int) -> int:
        lower = start + int(self.config.size * _END_BREAK_RATIO)
        window = text[lower:end]
        for index in range(len(window) - 1, -1, -1):
            if window[index].isspace():
                return lower + index + 1
        return end

    def _next_start(self, text: str, start: int, end: int) -> int:
        next_start = max(end - self.config.overlap, start + 1)
        limit = min(end, len(text))
        while next_start < limit:
            previous_is_space = next_start == 0 or text[next_start - 1].isspace()
            current_is_space = text[next_start].isspace()
            if previous_is_space or current_is_space:
                break
            next_start += 1
        while next_start < len(text) and text[next_start].isspace():
            next_start += 1
        return next_start


def _recursive_spans(
    text: str,
    config: ChunkerConfig,
    start: int = 0,
    end: int | None = None,
) -> list[tuple[int, int]]:
    """Return trimmed spans from the recursive strategy between ``start`` and ``end``."""
    stop = len(text) if end is None else end
    pieces = _split_pieces(text, start, stop, 0, config.size)
    groups = _merge_pieces(pieces, config.size)
    spans: list[tuple[int, int]] = []
    for index, (group_start, group_end, _group_pieces) in enumerate(groups):
        left = group_start
        if index > 0 and config.overlap > 0:
            left = _extend_with_overlap(left, group_end, groups[index - 1][2], config)
        left, right = _trim(text, left, group_end)
        if left < right:
            spans.append((left, right))
    return spans


def _split_pieces(
    text: str,
    start: int,
    end: int,
    separator_index: int,
    max_size: int,
) -> list[tuple[int, int]]:
    if end - start <= max_size:
        return [(start, end)]
    if separator_index >= len(SEPARATORS):
        return [(pos, min(pos + max_size, end)) for pos in range(start, end, max_size)]
    separator = SEPARATORS[separator_index]
    pieces: list[tuple[int, int]] = []
    position = start
    while position < end:
        found = text.find(separator, position, end)
        if found < 0:
            pieces.append((position, end))
            break
        cut = found + len(separator)
        pieces.append((position, cut))
        position = cut
    expanded: list[tuple[int, int]] = []
    for piece_start, piece_end in pieces:
        if piece_end - piece_start > max_size:
            expanded.extend(
                _split_pieces(text, piece_start, piece_end, separator_index + 1, max_size)
            )
        else:
            expanded.append((piece_start, piece_end))
    return expanded


def _merge_pieces(
    pieces: Sequence[tuple[int, int]], max_size: int
) -> list[tuple[int, int, list[tuple[int, int]]]]:
    groups: list[tuple[int, int, list[tuple[int, int]]]] = []
    current: list[tuple[int, int]] = []
    current_length = 0
    for piece_start, piece_end in pieces:
        piece_length = piece_end - piece_start
        if current and current_length + piece_length > max_size:
            groups.append((current[0][0], current[-1][1], current))
            current = []
            current_length = 0
        current.append((piece_start, piece_end))
        current_length += piece_length
    if current:
        groups.append((current[0][0], current[-1][1], current))
    return groups


def _extend_with_overlap(
    group_start: int,
    group_end: int,
    previous_pieces: Sequence[tuple[int, int]],
    config: ChunkerConfig,
) -> int:
    added = 0
    left = group_start
    for piece_start, piece_end in reversed(previous_pieces):
        piece_length = piece_end - piece_start
        if added + piece_length > config.overlap:
            break
        if group_end - piece_start > config.size:
            break
        left = piece_start
        added += piece_length
    return left


class RecursiveChunker(_ConfiguredChunker):
    """Separator-hierarchy chunker with whole-piece overlap."""

    def chunk(self, doc: ParsedDocument) -> list[ChunkDraft]:
        chunks: list[ChunkDraft] = []
        for start, end in _recursive_spans(doc.text, self.config):
            draft = self._draft(doc.text, start, end, heading_path_at(doc.headings, start))
            if draft is not None:
                chunks.append(draft)
        return chunks


class MarkdownHeaderChunker(_ConfiguredChunker):
    """Header-aware chunker; oversized sections fall back to recursive splitting."""

    def chunk(self, doc: ParsedDocument) -> list[ChunkDraft]:
        sections = _markdown_sections(doc.text)
        if not sections:
            return self._fallback(doc)
        chunks: list[ChunkDraft] = []
        for start, end, path in sections:
            chunks.extend(self._section_chunks(doc.text, start, end, path))
        return self._merge_short_siblings(doc.text, chunks)

    def _fallback(self, doc: ParsedDocument) -> list[ChunkDraft]:
        recursive = ChunkerConfig(
            strategy="recursive",
            size=self.config.size,
            overlap=self.config.overlap,
            min_size=self.config.min_size,
            context_header=self.config.context_header,
        )
        return RecursiveChunker(recursive).chunk(doc)

    def _section_chunks(
        self, text: str, start: int, end: int, path: tuple[str, ...]
    ) -> list[ChunkDraft]:
        if end - start <= self.config.size:
            draft = self._draft(text, start, end, path)
            return [draft] if draft is not None else []
        chunks: list[ChunkDraft] = []
        for span_start, span_end in _recursive_spans(text, self.config, start, end):
            draft = self._draft(text, span_start, span_end, path)
            if draft is not None:
                chunks.append(draft)
        return chunks

    def _merge_short_siblings(self, text: str, chunks: Sequence[ChunkDraft]) -> list[ChunkDraft]:
        merged: list[ChunkDraft] = []
        for chunk in chunks:
            if merged and self._can_merge(merged[-1], chunk):
                merged[-1] = self._merge(text, merged[-1], chunk)
            else:
                merged.append(chunk)
        return merged

    def _can_merge(self, previous: ChunkDraft, current: ChunkDraft) -> bool:
        if previous.heading_path[:-1] != current.heading_path[:-1]:
            return False
        if len(previous.text) >= self.config.min_size:
            return False
        union_start = min(previous.start, current.start)
        union_end = max(previous.end, current.end)
        return union_end - union_start <= self.config.size

    @staticmethod
    def _merge(text: str, previous: ChunkDraft, current: ChunkDraft) -> ChunkDraft:
        start = min(previous.start, current.start)
        end = max(previous.end, current.end)
        # Both spans come from the same section parent, so the union is a
        # contiguous canonical slice (including the heading of the next sibling).
        return ChunkDraft(
            start=start,
            end=end,
            text=text[start:end],
            heading_path=previous.heading_path,
        )


def _markdown_sections(text: str) -> list[tuple[int, int, tuple[str, ...]]]:
    """Return ``(start, end, heading_path)`` sections outside fenced code."""
    sections: list[tuple[int, int, tuple[str, ...]]] = []
    stack: list[tuple[int, str]] = []
    current_start = 0
    current_path: tuple[str, ...] = ()
    in_fence = False
    fence_char = ""
    offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.rstrip("\n")
        fence = _FENCE.match(stripped)
        if fence is not None:
            marker = fence.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
            elif marker[0] == fence_char:
                in_fence = False
        elif not in_fence:
            heading = _HEADING.match(stripped)
            if heading is not None and len(heading.group(1)) <= _MAX_HEADING_LEVEL:
                if offset > current_start:
                    sections.append((current_start, offset, current_path))
                level = len(heading.group(1))
                while stack and stack[-1][0] >= level:
                    stack.pop()
                stack.append((level, heading.group(2).strip()))
                current_path = tuple(item[1] for item in stack)
                current_start = offset
        offset += len(line)
    if len(text) > current_start:
        sections.append((current_start, len(text), current_path))
    return sections
