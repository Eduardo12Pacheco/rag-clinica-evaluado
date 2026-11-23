"""Quote-anchored gold evidence resolution (S34, D26).

Facts are verbatim quotes with a document id and optional alternatives. For one
index variant every quote is located in the document's canonical text and the
chunks overlapping at least half of the quote span form an *evidence unit*.
Retrieval metrics are computed over these units, never over ad-hoc keywords, so
re-chunking the corpus cannot silently change what "relevant" means.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from pydantic import Field

from clinic_rag.application.evaluation.dataset import GoldenQuestion
from clinic_rag.application.ports import ChunkRecord
from clinic_rag.domain.errors import DatasetError
from clinic_rag.domain.models import DomainModel

MIN_QUOTE_OVERLAP = 0.5


class Fact(DomainModel):
    """One verbatim business fact and its alternative phrasings."""

    id: str
    doc: str
    text: str = Field(min_length=1)
    alt: tuple[str, ...] = ()


class Facts(DomainModel):
    """The bundled facts contract indexed by id."""

    items: tuple[Fact, ...]

    def by_id(self) -> dict[str, Fact]:
        """Return a read-only-style lookup of every fact."""
        return {item.id: item for item in self.items}

    def get(self, fact_id: str) -> Fact:
        """Return one fact or raise a dataset error."""
        for item in self.items:
            if item.id == fact_id:
                return item
        raise DatasetError(f"unknown fact id: {fact_id}")


class GoldUnit(DomainModel):
    """The chunks that support one fact (or one of its alternatives)."""

    fact_ids: tuple[str, ...]
    chunk_ids: tuple[str, ...]


class GoldSet(DomainModel):
    """Resolved evidence for one question."""

    units: tuple[GoldUnit, ...] = ()

    @property
    def chunk_ids(self) -> list[str]:
        """Return every gold chunk id in stable first-seen order."""
        seen: set[str] = set()
        ordered: list[str] = []
        for unit in self.units:
            for chunk_id in unit.chunk_ids:
                if chunk_id not in seen:
                    seen.add(chunk_id)
                    ordered.append(chunk_id)
        return ordered

    @property
    def unit_sets(self) -> list[set[str]]:
        """Return the unit chunk sets used by the metric functions."""
        return [set(unit.chunk_ids) for unit in self.units]


def build_facts(raw: Sequence[Mapping[str, Any]]) -> Facts:
    """Validate a raw facts list and return the typed contract."""
    items: list[Fact] = []
    for row in raw:
        if not isinstance(row, Mapping):
            raise DatasetError("every fact must be a mapping")
        try:
            items.append(
                Fact(
                    id=str(row["id"]),
                    doc=str(row["doc"]),
                    text=str(row["text"]),
                    alt=tuple(str(item) for item in row.get("alt") or ()),
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise DatasetError(f"invalid fact {row.get('id')!r}: {exc}") from exc
    ids = [item.id for item in items]
    if len(set(ids)) != len(ids):
        raise DatasetError("fact ids must be unique")
    by_id = {item.id: item for item in items}
    for item in items:
        for alt_id in item.alt:
            if alt_id not in by_id:
                raise DatasetError(f"fact {item.id} references unknown alt {alt_id}")
    return Facts(items=tuple(items))


def resolve_gold(
    question: GoldenQuestion,
    *,
    facts: Facts,
    canonical_texts: Mapping[str, str],
    chunks_by_doc: Mapping[str, Sequence[ChunkRecord]],
) -> GoldSet:
    """Resolve the question's evidence fact ids to index chunks (S34)."""
    units: list[GoldUnit] = []
    seen_sets: set[frozenset[str]] = set()
    for fact_id in question.evidence:
        primary = facts.get(fact_id)
        for candidate in (primary, *(facts.get(alt_id) for alt_id in primary.alt)):
            quote_start = _locate(candidate.text, canonical_texts, candidate.doc)
            quote_end = quote_start + len(candidate.text)
            chunk_ids = tuple(
                chunk.chunk_id
                for chunk in sorted(
                    chunks_by_doc.get(candidate.doc, ()), key=lambda item: item.start
                )
                if _overlap(chunk.start, chunk.end, quote_start, quote_end) >= MIN_QUOTE_OVERLAP
            )
            if not chunk_ids:
                raise DatasetError(
                    f"fact {fact_id} ({candidate.id}) does not overlap any chunk of {candidate.doc}"
                )
            key = frozenset(chunk_ids)
            if key in seen_sets:
                continue
            seen_sets.add(key)
            units.append(
                GoldUnit(
                    fact_ids=tuple(
                        dict.fromkeys(
                            (
                                fact_id,
                                candidate.id,
                                *(candidate.alt if candidate is primary else ()),
                            )
                        )
                    ),
                    chunk_ids=chunk_ids,
                )
            )
    return GoldSet(units=tuple(units))


def _locate(quote: str, canonical_texts: Mapping[str, str], doc_id: str) -> int:
    try:
        text = canonical_texts[doc_id]
    except KeyError as exc:
        raise DatasetError(f"fact document is not indexed: {doc_id}") from exc
    first = text.find(quote)
    if first < 0:
        raise DatasetError(f"quote not found in {doc_id}: {quote[:60]!r}")
    if text.find(quote, first + 1) >= 0:
        raise DatasetError(f"quote occurs more than once in {doc_id}: {quote[:60]!r}")
    return first


def _overlap(chunk_start: int, chunk_end: int, quote_start: int, quote_end: int) -> float:
    span = max(1, quote_end - quote_start)
    intersection = max(0, min(chunk_end, quote_end) - max(chunk_start, quote_start))
    return intersection / span


__all__ = [
    "MIN_QUOTE_OVERLAP",
    "Fact",
    "Facts",
    "GoldSet",
    "GoldUnit",
    "build_facts",
    "resolve_gold",
]
