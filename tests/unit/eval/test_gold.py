"""Quote-anchored gold resolution (T12, S34)."""

from __future__ import annotations

import pytest

from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.application.evaluation.gold import (
    Fact,
    Facts,
    build_facts,
    resolve_gold,
)
from clinic_rag.application.ports import ChunkRecord
from clinic_rag.domain.errors import DatasetError
from clinic_rag.domain.models import Classification


def _chunk(chunk_id: str, doc: str, start: int, end: int) -> ChunkRecord:
    text = f"{doc}:{start}:{end}"
    return ChunkRecord(
        chunk_rowid=abs(hash(chunk_id)) % 100000,
        chunk_id=chunk_id,
        document_id=doc,
        version=1,
        ordinal=0,
        text=text,
        index_text=text,
        start=start,
        end=end,
        classification=Classification.PUBLIC,
        clearance=0,
    )


@pytest.fixture(scope="module")
def facts() -> Facts:
    return YamlDatasetRepository().load_facts()


def test_facts_contract_loads(facts: Facts) -> None:
    assert facts.get("F-HOR-01").doc == "horarios-y-sedes"
    assert "F-FAQ-01" in facts.get("F-HOR-01").alt
    with pytest.raises(DatasetError):
        facts.get("F-NOPE")


def test_resolve_gold_uses_overlap_and_alts(facts: Facts) -> None:
    question = YamlDatasetRepository().load_golden().question("Q001")
    quote = facts.get("F-HOR-01").text
    alt = facts.get("F-FAQ-01")
    canonical = {
        "horarios-y-sedes": f"# Horarios\n\n{quote}\n\nOtra sección.",
        "preguntas-frecuentes": f"# FAQ\n\n{alt.text}\n",
    }
    start = canonical["horarios-y-sedes"].index(quote)
    # First chunk overlaps the quote by more than half, the second only by a few chars.
    chunks = {
        "horarios-y-sedes": [
            _chunk("c1", "horarios-y-sedes", max(0, start - 10), start + len(quote) - 5),
            _chunk("c2", "horarios-y-sedes", start + len(quote) - 2, start + len(quote) + 20),
        ],
        "preguntas-frecuentes": [_chunk("faq", "preguntas-frecuentes", 0, 1000)],
    }

    gold = resolve_gold(question, facts=facts, canonical_texts=canonical, chunks_by_doc=chunks)

    assert gold.units
    assert "c1" in gold.chunk_ids
    first = next(unit for unit in gold.units if "c1" in unit.chunk_ids)
    assert set(first.fact_ids) >= {"F-HOR-01", "F-FAQ-01"}


def test_resolve_gold_dedupes_identical_units(facts: Facts) -> None:
    question = YamlDatasetRepository().load_golden().question("Q041")
    canonical: dict[str, str] = {}
    chunks: dict[str, list[ChunkRecord]] = {}
    selected: set[str] = set(question.evidence)
    for fact_id in question.evidence:
        selected.update(facts.get(fact_id).alt)
    by_doc: dict[str, list[str]] = {}
    for fact_id in selected:
        fact = facts.get(fact_id)
        by_doc.setdefault(fact.doc, []).append(fact.text)
    for doc, quotes in by_doc.items():
        canonical[doc] = "# Doc\n\n" + "\n".join(quotes) + "\n"
        chunks[doc] = [_chunk(doc, doc, 0, len(canonical[doc]))]

    gold = resolve_gold(question, facts=facts, canonical_texts=canonical, chunks_by_doc=chunks)

    # F-SER-01 and its alt F-FAQ-05 live in different documents (different chunks);
    # units are only collapsed when their chunk sets are literally identical.
    assert len(gold.units) == 2
    assert len(gold.chunk_ids) == 2


def test_resolve_gold_rejects_missing_or_duplicated_quote(facts: Facts) -> None:
    question = YamlDatasetRepository().load_golden().question("Q001")
    quote = facts.get("F-HOR-01").text
    chunks = {"horarios-y-sedes": [_chunk("c1", "horarios-y-sedes", 0, 1000)]}

    with pytest.raises(DatasetError, match="not found"):
        resolve_gold(
            question,
            facts=facts,
            canonical_texts={"horarios-y-sedes": "texto distinto"},
            chunks_by_doc=chunks,
        )

    with pytest.raises(DatasetError, match="more than once"):
        resolve_gold(
            question,
            facts=facts,
            canonical_texts={"horarios-y-sedes": f"{quote}\n{quote}"},
            chunks_by_doc=chunks,
        )


def test_build_facts_rejects_unknown_alt() -> None:
    with pytest.raises(DatasetError):
        build_facts([{"id": "F-1", "doc": "d", "text": "t", "alt": ["F-2"]}])


def test_resolve_gold_without_evidence_is_empty(facts: Facts) -> None:
    question = YamlDatasetRepository().load_golden().question("Q069")

    gold = resolve_gold(question, facts=facts, canonical_texts={}, chunks_by_doc={})

    assert gold.units == ()
    assert gold.chunk_ids == []


__all__ = ["Fact"]
