"""Shared ingestion fixtures (T7)."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest
from sqlalchemy.engine import Engine

from clinic_rag.adapters.embeddings.fake import FakeEmbeddings
from clinic_rag.adapters.parsers.registry import ParserRegistry
from clinic_rag.adapters.parsers.sidecar import YamlSidecarReader
from clinic_rag.adapters.storage.audit_repo import SqlAuditLog
from clinic_rag.adapters.storage.clock import FrozenClock
from clinic_rag.adapters.storage.engine import make_engine, run_migrations
from clinic_rag.adapters.storage.lexical_index import Fts5Index
from clinic_rag.adapters.storage.repositories import SqlDocumentStore
from clinic_rag.adapters.storage.vector_index import (
    BruteForceIndex,
    SqliteVecIndex,
    make_vector_index,
)
from clinic_rag.application.services.ingest import IngestService
from clinic_rag.config import Settings
from clinic_rag.domain.errors import EmbeddingUnavailable
from clinic_rag.domain.models import EmbeddingProfile

FROZEN = FrozenClock(datetime(2026, 12, 1, 14, 0, tzinfo=UTC))


class CountingEmbeddings:
    """Fake embeddings that count batches and texts, for idempotency assertions."""

    def __init__(self) -> None:
        self._inner = FakeEmbeddings()
        self.document_calls = 0
        self.embedded_texts = 0
        self.fail_after: int | None = None

    @property
    def profile(self) -> EmbeddingProfile:
        return self._inner.profile

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if self.fail_after is not None and self.document_calls >= self.fail_after:
            raise EmbeddingUnavailable("embedding backend failed")
        self.document_calls += 1
        self.embedded_texts += len(texts)
        return self._inner.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._inner.embed_query(text)


@dataclass
class IngestHarness:
    """Everything a T7 integration test needs to observe the pipeline."""

    service: IngestService
    store: SqlDocumentStore
    lexical: Fts5Index
    vector: SqliteVecIndex | BruteForceIndex
    audit: SqlAuditLog
    engine: Engine
    embeddings: CountingEmbeddings
    settings: Settings
    clock: FrozenClock = field(default_factory=lambda: FROZEN)


@pytest.fixture
def ingest_harness(tmp_path) -> Iterator[IngestHarness]:
    settings = Settings(home=tmp_path, fake=True, chunker="markdown_600", analyzer="fold_stem")
    engine = make_engine(tmp_path / "clinic.db")
    run_migrations(engine)
    lexical = Fts5Index(engine, stem=True)
    vector = make_vector_index(engine)
    store = SqlDocumentStore(engine, lexical=lexical, vector=vector, clock=FROZEN)
    audit = SqlAuditLog(engine, clock=FROZEN)
    embeddings = CountingEmbeddings()
    service = IngestService(
        store=store,
        embeddings=embeddings,
        audit=audit,
        clock=FROZEN,
        settings=settings,
        registry=ParserRegistry(),
        sidecar_reader=YamlSidecarReader(),
    )
    try:
        yield IngestHarness(
            service=service,
            store=store,
            lexical=lexical,
            vector=vector,
            audit=audit,
            engine=engine,
            embeddings=embeddings,
            settings=settings,
        )
    finally:
        engine.dispose()
