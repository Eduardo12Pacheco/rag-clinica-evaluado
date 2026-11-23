"""Graph dependencies, bounded-run settings and observability ports (D14, D30)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Protocol

from clinic_rag.application.ports import (
    AuditLogPort,
    ChatModelPort,
    ClockPort,
    ConversationStorePort,
    IdGenerator,
    JudgePort,
    TraceRecord,
)
from clinic_rag.application.services.retrieval import RetrievalResult
from clinic_rag.config import Settings
from clinic_rag.domain.guardrails import guard_input
from clinic_rag.domain.leak import LeakDetector
from clinic_rag.domain.models import (
    Answer,
    GuardOutcome,
    JudgeKind,
    RetrievalMode,
    Role,
    RunOptions,
)


class RetrievalPort(Protocol):
    """The slice of the retrieval service the graph depends on."""

    def search(
        self,
        query: str,
        *,
        role: Role = Role.PATIENT,
        k: int = 5,
        mode: RetrievalMode | str = RetrievalMode.HYBRID,
        rerank: bool | None = None,
    ) -> RetrievalResult:
        """Return the chunks the role may read for a query."""
        ...

    def internal_fingerprints(self) -> LeakDetector:
        """Return the cached internal leak detector."""
        ...


class TraceSink(Protocol):
    """Persist the trace of one graph run."""

    def record(  # noqa: PLR0913 - one trace row has seven fields
        self,
        *,
        run_id: str,
        role: Role,
        channel: str,
        question: str,
        answer: Answer,
        trace: list[dict[str, object]],
        llm_log: list[dict[str, object]],
    ) -> TraceRecord | None:
        """Store a trace and return the stored record."""
        ...


@dataclass(frozen=True)
class GraphSettings:
    """Bounded-run limits and defaults derived from ``Settings`` (D14, D31)."""

    k: int = 5
    mode: RetrievalMode = RetrievalMode.HYBRID
    judge: JudgeKind = JudgeKind.DETERMINISTIC
    context_k: int = 5
    include_flagged: bool = False
    rerank: bool | None = None
    max_retrieval_rounds: int = 2
    max_generation_attempts: int = 2
    max_llm_calls: int = 14
    max_sub_queries: int = 3
    history_turns: int = 3
    grade_chunk_chars: int = 700
    max_grade_chunks: int = 12

    @classmethod
    def from_settings(cls, settings: Settings) -> GraphSettings:
        """Build graph limits from the process settings."""
        return cls(
            k=settings.k,
            mode=RetrievalMode(settings.retrieval_mode),
            judge=JudgeKind(settings.judge),
            context_k=settings.context_k,
            include_flagged=settings.include_flagged,
            max_retrieval_rounds=settings.max_retrieval_rounds,
            max_generation_attempts=settings.max_generation_attempts,
            max_llm_calls=settings.max_llm_calls,
        )

    def default_options(self) -> RunOptions:
        """Return the run options applied when the caller sends none."""
        return RunOptions(
            k=self.k,
            mode=self.mode,
            rerank=self.rerank,
            judge=self.judge,
            context_k=self.context_k,
            include_flagged=self.include_flagged,
        )


@dataclass
class GraphDeps:
    """Everything the compiled graph may call; only ports and pure modules."""

    chat: ChatModelPort
    retrieval: RetrievalPort
    audit: AuditLogPort
    clock: ClockPort
    ids: IdGenerator
    settings: GraphSettings
    judges: Mapping[JudgeKind, JudgePort] = field(default_factory=dict)
    trace_sink: TraceSink | None = None
    conversations: ConversationStorePort | None = None
    models: dict[str, str] = field(default_factory=dict)
    guard: Callable[[str, Role], GuardOutcome] = guard_input


__all__ = [
    "GraphDeps",
    "GraphSettings",
    "RetrievalPort",
    "TraceSink",
]
