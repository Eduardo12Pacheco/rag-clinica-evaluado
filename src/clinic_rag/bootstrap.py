"""Composition root: build the adapters and services from settings (T7, T11).

One container owns every adapter of a process: SQLite engine and migrations,
FTS5 and vector indexes, document/audit/trace/conversation repositories, the
configured embedding and chat models, the retrieval service, the LangGraph
runner (with its checkpoint saver) and the ingestion service. CLI, API, MCP and
the SDK facade all build on top of this single wiring.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.engine import Engine

from clinic_rag.adapters.embeddings.factory import build_embeddings
from clinic_rag.adapters.llm.factory import build_chat
from clinic_rag.adapters.observability.ids import UlidLikeIds
from clinic_rag.adapters.observability.tracing import TraceRecorder
from clinic_rag.adapters.parsers.registry import ParserRegistry
from clinic_rag.adapters.parsers.sidecar import YamlSidecarReader
from clinic_rag.adapters.rerank.factory import build_reranker
from clinic_rag.adapters.storage.audit_repo import SqlAuditLog
from clinic_rag.adapters.storage.auth_repo import AuthRepository
from clinic_rag.adapters.storage.checkpointer import create_checkpointer
from clinic_rag.adapters.storage.clock import SystemClock
from clinic_rag.adapters.storage.engine import make_engine, run_migrations
from clinic_rag.adapters.storage.lexical_index import Fts5Index
from clinic_rag.adapters.storage.repositories import SqlConversationStore, SqlDocumentStore
from clinic_rag.adapters.storage.trace_repo import SqlTraceStore
from clinic_rag.adapters.storage.vector_index import (
    BruteForceIndex,
    SqliteVecIndex,
    make_vector_index,
)
from clinic_rag.application.evaluation.judge import DeterministicJudge, LlmJudge
from clinic_rag.application.graph.deps import GraphDeps, GraphSettings
from clinic_rag.application.graph.runner import RagRunner
from clinic_rag.application.ports import (
    ChatModelPort,
    DocumentStore,
    EmbeddingsPort,
    IdGenerator,
    RerankerPort,
)
from clinic_rag.application.services.ingest import IngestService
from clinic_rag.application.services.retrieval import RetrievalService
from clinic_rag.config import Settings
from clinic_rag.domain.models import JudgeKind


@dataclass
class Container:
    """Process-wide composition root shared by CLI, API, MCP and the SDK."""

    settings: Settings
    engine: Engine
    lexical: Fts5Index
    vector: SqliteVecIndex | BruteForceIndex
    document_store: DocumentStore
    audit: SqlAuditLog
    traces: SqlTraceStore
    conversations: SqlConversationStore
    embeddings: EmbeddingsPort
    chat: ChatModelPort
    reranker: RerankerPort | None
    ingest: IngestService
    retrieval: RetrievalService
    clock: SystemClock
    ids: IdGenerator
    graph_deps: GraphDeps
    runner: RagRunner
    checkpointer: Any
    auth: AuthRepository

    @property
    def vector_backend(self) -> str:
        """Return the active vector backend (``sqlite-vec`` or ``bruteforce``)."""
        return self.vector.backend

    def close(self) -> None:
        """Close the checkpointer connection and dispose the SQLAlchemy engine."""
        connection = getattr(self.checkpointer, "conn", None)
        if connection is not None:
            with contextlib.suppress(Exception):
                connection.close()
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
    traces = SqlTraceStore(engine)
    conversations = SqlConversationStore(engine, clock=clock)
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
    chat = build_chat(settings, retrieval=retrieval)
    checkpointer = create_checkpointer(home)
    graph_deps = GraphDeps(
        chat=chat,
        retrieval=retrieval,
        audit=audit,
        clock=clock,
        ids=UlidLikeIds(),
        settings=GraphSettings.from_settings(settings),
        judges={
            JudgeKind.DETERMINISTIC: DeterministicJudge(),
            JudgeKind.LLM: LlmJudge(chat),
        },
        trace_sink=TraceRecorder(traces, clock=clock),
        conversations=conversations,
        models={
            "chat": chat.name,
            "embeddings": embeddings.profile.id,
            "reranker": reranker.name if reranker is not None else "none",
        },
    )
    runner = RagRunner(graph_deps, checkpointer=checkpointer)
    auth = AuthRepository(engine, clock=clock)
    return Container(
        settings=settings,
        engine=engine,
        lexical=lexical,
        vector=vector,
        document_store=store,
        audit=audit,
        traces=traces,
        conversations=conversations,
        embeddings=embeddings,
        chat=chat,
        reranker=reranker,
        ingest=ingest,
        retrieval=retrieval,
        clock=clock,
        ids=graph_deps.ids,
        graph_deps=graph_deps,
        runner=runner,
        checkpointer=checkpointer,
        auth=auth,
    )


def _db_path(home: Path) -> Path:
    return home / "clinic.db"


from clinic_rag.application.facade import register_runtime_factory  # noqa: E402 - avoid cycle

register_runtime_factory(build_container)

__all__ = ["Container", "build_container"]
