"""Build a fully wired retrieval harness over the bundled knowledge base.

Integration and property tests share this builder so both exercise the same
16-document index (15 public + 1 internal) and the same fake embeddings.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import clinic_rag
from clinic_rag.adapters.embeddings.fake import FakeEmbeddings
from clinic_rag.adapters.parsers.registry import ParserRegistry
from clinic_rag.adapters.parsers.sidecar import YamlSidecarReader
from clinic_rag.adapters.rerank.fake import FakeReranker
from clinic_rag.adapters.storage.audit_repo import SqlAuditLog
from clinic_rag.adapters.storage.clock import FrozenClock
from clinic_rag.adapters.storage.engine import make_engine, run_migrations
from clinic_rag.adapters.storage.lexical_index import Fts5Index
from clinic_rag.adapters.storage.repositories import SqlDocumentStore
from clinic_rag.adapters.storage.vector_index import make_vector_index
from clinic_rag.application.ports import RerankerPort, VectorIndexPort
from clinic_rag.application.services.ingest import IngestService
from clinic_rag.application.services.retrieval import RetrievalService
from clinic_rag.config import Settings

SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"
KB = SAMPLE / "kb"
INTERNAL = SAMPLE / "kb-internal"
ADVERSARIAL = SAMPLE / "adversarial"
FROZEN = FrozenClock(datetime(2026, 12, 1, 14, 0, tzinfo=UTC))


@dataclass
class RetrievalHarness:
    """Everything a retrieval test needs to observe the service."""

    service: RetrievalService
    ingest: IngestService
    store: SqlDocumentStore
    lexical: Fts5Index
    vector: VectorIndexPort
    audit: SqlAuditLog
    engine: object
    embeddings: FakeEmbeddings
    settings: Settings
    reranker: RerankerPort
    clock: FrozenClock


def build_retrieval_harness(
    home: Path,
    *,
    vector: VectorIndexPort | None = None,
    reranker: RerankerPort | None = None,
) -> RetrievalHarness:
    """Create a migrated home, ingest the bundled KB and build the service."""
    settings = Settings(home=home, fake=True, chunker="markdown_600", analyzer="fold_stem")
    engine = make_engine(home / "clinic.db")
    run_migrations(engine)
    lexical = Fts5Index(engine, stem=True)
    active_vector: VectorIndexPort = vector or make_vector_index(engine)
    store = SqlDocumentStore(engine, lexical=lexical, vector=active_vector, clock=FROZEN)
    audit = SqlAuditLog(engine, clock=FROZEN)
    embeddings = FakeEmbeddings()
    ingest = IngestService(
        store=store,
        embeddings=embeddings,
        audit=audit,
        clock=FROZEN,
        settings=settings,
        registry=ParserRegistry(),
        sidecar_reader=YamlSidecarReader(),
    )
    ingest.ingest_path(KB)
    ingest.ingest_path(INTERNAL)
    active_reranker: RerankerPort = reranker or FakeReranker()
    service = RetrievalService(
        store=store,
        lexical=lexical,
        vector=active_vector,
        embeddings=embeddings,
        audit=audit,
        settings=settings,
        reranker=active_reranker,
    )
    return RetrievalHarness(
        service=service,
        ingest=ingest,
        store=store,
        lexical=lexical,
        vector=active_vector,
        audit=audit,
        engine=engine,
        embeddings=embeddings,
        settings=settings,
        reranker=active_reranker,
        clock=FROZEN,
    )


__all__ = [
    "ADVERSARIAL",
    "INTERNAL",
    "KB",
    "RetrievalHarness",
    "build_retrieval_harness",
]
