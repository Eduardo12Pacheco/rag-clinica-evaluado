"""Gold quotes resolve for every chunking strategy of the default grid (T12, S34)."""

from __future__ import annotations

from pathlib import Path

import pytest

import clinic_rag
from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.application.evaluation.gold import resolve_gold
from clinic_rag.application.ports import DocumentFilters
from clinic_rag.bootstrap import build_container
from clinic_rag.config import Settings
from clinic_rag.domain.models import Role

SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"
CHUNKERS = ("fixed_400_80", "recursive_400_80", "markdown_600", "markdown_300")


@pytest.fixture(scope="module")
def dataset():
    return YamlDatasetRepository().load_golden()


@pytest.fixture(scope="module")
def facts():
    return YamlDatasetRepository().load_facts()


def _snapshot(home: Path, chunker: str):
    settings = Settings(home=home, fake=True, chunker=chunker, analyzer="fold_stem")
    container = build_container(settings)
    try:
        container.ingest.ingest_path(SAMPLE / "kb")
        container.ingest.ingest_path(SAMPLE / "kb-internal")
        container.ingest.ingest_path(SAMPLE / "adversarial", allow_flagged=True)
        container.retrieval.ensure_embeddings()
        canonical: dict[str, str] = {}
        chunks: dict[str, list] = {}
        for summary in container.document_store.list_documents(
            DocumentFilters(role=Role.OPERATOR, limit=200)
        ):
            version = container.document_store.current_version(summary.id)
            assert version is not None
            canonical[summary.id] = version.canonical_text
            chunks[summary.id] = list(container.document_store.list_chunks(summary.id))
        return canonical, chunks
    finally:
        container.close()


@pytest.mark.parametrize("chunker", CHUNKERS)
def test_every_answerable_question_resolves_for_every_chunker(
    tmp_path: Path, dataset, facts, chunker: str
) -> None:
    canonical, chunks = _snapshot(tmp_path, chunker)
    answerable = [question for question in dataset.questions if question.evidence]

    assert len(answerable) == 76
    for question in answerable:
        gold = resolve_gold(
            question,
            facts=facts,
            canonical_texts=canonical,
            chunks_by_doc=chunks,
        )
        assert gold.units, f"{question.id} has no evidence units with {chunker}"
        assert gold.chunk_ids, f"{question.id} has no gold chunks with {chunker}"


def test_every_fact_quote_is_unique_in_its_document(tmp_path: Path, facts) -> None:
    canonical, _ = _snapshot(tmp_path, "markdown_600")

    for fact in facts.items:
        document = canonical[fact.doc]
        assert document.count(fact.text) == 1, f"{fact.id} appears {document.count(fact.text)}x"
