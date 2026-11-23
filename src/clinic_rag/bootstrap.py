"""Composition root: build the adapters and services from settings (T7)."""

from __future__ import annotations

import contextlib
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.engine import Engine

from clinic_rag.adapters.embeddings.factory import build_embeddings
from clinic_rag.adapters.parsers.registry import ParserRegistry
from clinic_rag.adapters.parsers.sidecar import YamlSidecarReader
from clinic_rag.adapters.rerank.factory import build_reranker
from clinic_rag.adapters.storage.audit_repo import SqlAuditLog
from clinic_rag.adapters.storage.clock import SystemClock
from clinic_rag.adapters.storage.engine import make_engine, run_migrations
from clinic_rag.adapters.storage.lexical_index import Fts5Index
from clinic_rag.adapters.storage.repositories import SqlDocumentStore
from clinic_rag.adapters.storage.vector_index import (
    BruteForceIndex,
    SqliteVecIndex,
    make_vector_index,
)
from clinic_rag.application.ports import EmbeddingsPort, RerankerPort
from clinic_rag.application.services.ingest import IngestService
from clinic_rag.application.services.retrieval import RetrievalService
from clinic_rag.config import Settings


@dataclass
class Container:
    """Process-wide composition root shared by CLI, API and MCP."""

    settings: Settings
    engine: Engine
    lexical: Fts5Index
    vector: SqliteVecIndex | BruteForceIndex
    document_store: SqlDocumentStore
    audit: SqlAuditLog
    embeddings: EmbeddingsPort
    reranker: RerankerPort | None
    ingest: IngestService
    retrieval: RetrievalService
    clock: SystemClock

    def close(self) -> None:
        """Dispose the SQLAlchemy engine."""
        self.engine.dispose()


def build_container(settings: Settings) -> Container:
    """Create the data directory, migrate the database and wire the services."""
    home = settings.data_dir
    home.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        home.chmod(0o700)
    engine = make_engine(_db_path(home))
    run_migrations(engine)
    clock = SystemClock()
    lexical = Fts5Index(engine, stem=settings.stem_analyzer)
    vector = make_vector_index(engine)
    store = SqlDocumentStore(engine, lexical=lexical, vector=vector, clock=clock)
    audit = SqlAuditLog(engine, clock=clock)
    embeddings = build_embeddings(settings)
    reranker = build_reranker(settings)
    ingest = IngestService(
        store=store,
        embeddings=embeddings,
        audit=audit,
        clock=clock,
        settings=settings,
        registry=ParserRegistry(),
        sidecar_reader=YamlSidecarReader(),
    )
    retrieval = RetrievalService(
        store=store,
        lexical=lexical,
        vector=vector,
        embeddings=embeddings,
        audit=audit,
        settings=settings,
        reranker=reranker,
    )
    return Container(
        settings=settings,
        engine=engine,
        lexical=lexical,
        vector=vector,
        document_store=store,
        audit=audit,
        embeddings=embeddings,
        reranker=reranker,
        ingest=ingest,
        retrieval=retrieval,
        clock=clock,
    )


def _db_path(home: Path) -> Path:
    return home / "clinic.db"


__all__ = ["Container", "build_container"]
