"""Stable SDK facade over the composition root (S1).

The facade is the only public entry point of the SDK. It never builds adapters
itself: ``from_settings`` asks the composition root for a runtime, and every
method delegates to one application service. That keeps the public API small,
typed and independent of the CLI, REST API or MCP server built on top of it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from types import TracebackType
from typing import Protocol, Self

from clinic_rag.application.graph.runner import RagRunner
from clinic_rag.application.ports import DocumentFilters, DocumentStore
from clinic_rag.application.services.ingest import IngestService
from clinic_rag.application.services.retrieval import RetrievalService
from clinic_rag.config import Settings
from clinic_rag.domain.models import (
    Answer,
    Classification,
    DocumentSummary,
    IngestReport,
    RagEvent,
    RetrievalMode,
    RetrievedChunk,
    Role,
    RunOptions,
)


class RagRuntime(Protocol):
    """The slice of the composition root the facade depends on."""

    document_store: DocumentStore
    ingest: IngestService
    retrieval: RetrievalService
    runner: RagRunner

    def close(self) -> None:
        """Release the database engine and the checkpointer connection."""
        ...


RuntimeFactory = Callable[[Settings], RagRuntime]

_runtime_factory: RuntimeFactory | None = None


def register_runtime_factory(factory: RuntimeFactory) -> None:
    """Register the composition root used by ``ClinicRag.from_settings``.

    The composition root lives outside ``application`` (it imports adapters), so
    the top-level package registers it at import time instead of the facade
    importing it directly (that would break the hexagonal import contract).
    """
    global _runtime_factory  # noqa: PLW0603 - one process-wide composition root
    _runtime_factory = factory


class ClinicRag:
    """Typed SDK facade: ask, stream, search, ingest and list documents."""

    def __init__(self, runtime: RagRuntime) -> None:
        self._runtime = runtime

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> Self:
        """Build the full local stack (SQLite, indexes, models) from settings."""
        if _runtime_factory is None:  # pragma: no cover - package import registers it
            raise RuntimeError(
                "The composition root is not registered; import clinic_rag instead of "
                "clinic_rag.application.facade"
            )
        return cls(_runtime_factory(settings or Settings()))

    # ------------------------------------------------------------------ queries
    def ask(
        self,
        question: str,
        *,
        role: Role = Role.PATIENT,
        conversation_id: str | None = None,
        options: RunOptions | None = None,
    ) -> Answer:
        """Answer one question through the agentic RAG pipeline."""
        return self._runtime.runner.run(
            question,
            role=role,
            options=options,
            conversation_id=conversation_id,
            channel="sdk",
        )

    def stream(
        self,
        question: str,
        *,
        role: Role = Role.PATIENT,
        conversation_id: str | None = None,
        options: RunOptions | None = None,
    ) -> Iterator[RagEvent]:
        """Stream typed events for one question, ending with ``answer`` and ``done``."""
        yield from self._runtime.runner.stream(
            question,
            role=role,
            options=options,
            conversation_id=conversation_id,
            channel="sdk",
        )

    def search(
        self,
        query: str,
        *,
        role: Role = Role.PATIENT,
        k: int = 5,
        mode: RetrievalMode | str = RetrievalMode.HYBRID,
        rerank: bool | None = None,
    ) -> list[RetrievedChunk]:
        """Return the chunks the role may read, ranked by the selected mode."""
        result = self._runtime.retrieval.search(
            query,
            role=role,
            k=k,
            mode=mode,
            rerank=rerank,
        )
        return list(result.items)

    # --------------------------------------------------------------- ingestion
    def ingest_path(
        self,
        path: str | Path,
        *,
        classification: str | Classification | None = None,
        allow_flagged: bool = False,
    ) -> IngestReport:
        """Ingest a file or directory, returning aggregate counts."""
        return self._runtime.ingest.ingest_path(
            path,
            classification=classification,
            allow_flagged=allow_flagged,
        )

    def list_documents(self, role: Role = Role.PATIENT) -> list[DocumentSummary]:
        """List the documents readable at the role's clearance."""
        return self._runtime.document_store.list_documents(DocumentFilters(role=role))

    # ------------------------------------------------------------------ cleanup
    def close(self) -> None:
        """Release the database engine, the checkpointer and pooled resources."""
        self._runtime.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        del exc_type, exc, traceback
        self.close()


__all__ = ["ClinicRag", "register_runtime_factory"]
