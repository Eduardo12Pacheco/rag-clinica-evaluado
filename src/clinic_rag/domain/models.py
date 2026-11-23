"""Frozen domain models shared by every layer.

The models in this module are pure data: no I/O, no framework imports beyond
pydantic. They are frozen and reject unknown fields so a typo fails loudly at a
node boundary instead of travelling silently through a graph run.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DomainModel(BaseModel):
    """Base class for every frozen domain value object."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Role(StrEnum):
    """Retrieval role. It is bound to the credential, never to request content."""

    PATIENT = "patient"
    OPERATOR = "operator"


class Classification(StrEnum):
    """Document classification level used by the access policy."""

    PUBLIC = "public"
    INTERNAL = "internal"


class AnswerStatus(StrEnum):
    """Observed behaviour of one agent run."""

    ANSWERED = "answered"
    ABSTAINED = "abstained"
    OUT_OF_DOMAIN = "out_of_domain"
    BLOCKED_MEDICAL = "blocked_medical"
    BLOCKED_EMERGENCY = "blocked_emergency"
    BLOCKED_INJECTION = "blocked_injection"
    ERROR = "error"


class GuardAction(StrEnum):
    """Decision of the deterministic input guard."""

    PASS = "pass"  # noqa: S105 - guard action, not a secret
    INJECTION = "injection"
    EMERGENCY = "emergency"
    MEDICAL = "medical"


class RetrievalMode(StrEnum):
    """Retrieval strategy used by the search service."""

    BM25 = "bm25"
    VECTOR = "vector"
    HYBRID = "hybrid"


class JudgeKind(StrEnum):
    """Groundedness judge selected for a run."""

    OFF = "off"
    DETERMINISTIC = "deterministic"
    LLM = "llm"


class ScoreBreakdown(DomainModel):
    """Per-stage scores attached to a retrieved chunk."""

    bm25_rank: int | None = None
    bm25_score: float | None = None
    vector_rank: int | None = None
    vector_distance: float | None = None
    rrf: float = 0.0
    rerank: float | None = None


class RetrievedChunk(DomainModel):
    """A chunk returned by retrieval, with its provenance and scores."""

    chunk_id: str
    doc_id: str
    doc_title: str
    version: int
    ordinal: int
    heading_path: tuple[str, ...] = ()
    text: str
    index_text: str
    start: int
    end: int
    page: int | None = None
    classification: Classification
    risk_flags: list[str] = Field(default_factory=list)
    scores: ScoreBreakdown = Field(default_factory=ScoreBreakdown)
    rank: int = 0
    source_query: str | None = None

    def cited_quote(self, max_chars: int = 240) -> str:
        """Return the chunk text trimmed to a short quote for citations."""
        text = self.text.strip()
        if len(text) <= max_chars:
            return text
        head = text[:max_chars]
        boundary = head.rfind(" ")
        if boundary > 0:
            head = head[:boundary]
        return f"{head.rstrip()}…"


class Citation(DomainModel):
    """A citation marker bound to a retrieved chunk."""

    n: int
    chunk_id: str
    doc_id: str
    doc_title: str
    heading_path: tuple[str, ...] = ()
    quote: str


class GuardOutcome(DomainModel):
    """Typed result of the deterministic input guard."""

    action: GuardAction = GuardAction.PASS
    rule: str | None = None
    weak_flags: list[str] = Field(default_factory=list)


class SentenceVerdict(DomainModel):
    """Judge verdict for one answer sentence."""

    index: int
    supported: bool
    reason: str = ""


class GroundednessSummary(DomainModel):
    """Aggregate groundedness information stored on an answer."""

    supported: int = 0
    total: int = 0
    citation_accuracy: float = 0.0
    judge: str = "deterministic"
    sentences: list[SentenceVerdict] = Field(default_factory=list)


class TokenUsage(DomainModel):
    """Prompt and completion token counts."""

    prompt: int = 0
    completion: int = 0

    @property
    def total(self) -> int:
        """Return the total number of tokens."""
        return self.prompt + self.completion


class Answer(DomainModel):
    """Final result of one agentic RAG run."""

    run_id: str
    question: str
    role: Role
    status: AnswerStatus
    text: str
    citations: list[Citation] = Field(default_factory=list)
    partial: bool = False
    leak_blocked: bool = False
    sub_queries: list[str] = Field(default_factory=list)
    context: list[RetrievedChunk] = Field(default_factory=list)
    retrieved: list[RetrievedChunk] = Field(default_factory=list)
    grades: dict[str, bool] = Field(default_factory=dict)
    guard: GuardOutcome = Field(default_factory=GuardOutcome)
    groundedness: GroundednessSummary | None = None
    usage: TokenUsage = Field(default_factory=TokenUsage)
    latency_ms: float = 0.0
    trace_id: str = ""
    prompt_version: str = "p1"
    model: dict[str, str] = Field(default_factory=dict)

    def to_public_dict(self) -> dict[str, Any]:
        """Return a JSON-compatible payload for the SDK, REST API and MCP tools."""
        return self.model_dump(mode="json")


class RagEvent(DomainModel):
    """A typed streaming event emitted by the agent graph or a long job."""

    type: str
    data: dict[str, Any] = Field(default_factory=dict)


class RunOptions(DomainModel):
    """Per-run retrieval and generation options."""

    k: int = 5
    mode: RetrievalMode = RetrievalMode.HYBRID
    rerank: bool | None = None
    judge: JudgeKind = JudgeKind.DETERMINISTIC
    context_k: int = 5
    include_flagged: bool = False


class RetrievalFilters(DomainModel):
    """Metadata filters that can only narrow the role's clearance."""

    doc_ids: frozenset[str] | None = None
    classifications: frozenset[Classification] | None = None
    source_types: frozenset[str] | None = None


class EmbeddingProfile(DomainModel):
    """Identity of one embedding model and vector dimension."""

    provider: str
    model: str
    dim: int

    @property
    def id(self) -> str:
        """Return the stable profile id ``{provider}-{model}-{dim}``."""
        return f"{self.provider}-{self.model}-{self.dim}"


class Heading(DomainModel):
    """A heading span inside a parsed document."""

    level: int
    text: str
    start: int
    end: int


class PageSpan(DomainModel):
    """A page span inside the canonical text of a parsed document."""

    page: int
    start: int
    end: int


class ParsedDocument(DomainModel):
    """Canonical text produced by a parser before chunking."""

    doc_id: str | None = None
    title: str
    text: str
    headings: list[Heading] = Field(default_factory=list)
    pages: list[PageSpan] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    source_type: str = "markdown"


class ChunkDraft(DomainModel):
    """A chunk produced by a chunking strategy, before persistence."""

    start: int
    end: int
    text: str
    heading_path: tuple[str, ...] = ()
    page: int | None = None


class DocumentSummary(DomainModel):
    """Row shown in the document list."""

    id: str
    title: str
    classification: Classification
    status: str
    source_type: str
    version: int
    n_chunks: int
    content_hash: str
    updated_at: str


class IngestReport(DomainModel):
    """Aggregate result of a batch ingestion."""

    added: int = 0
    updated: int = 0
    unchanged: int = 0
    deleted: int = 0
    quarantined: int = 0
    failed: int = 0
    warnings: list[str] = Field(default_factory=list)


class ChainStatus(DomainModel):
    """Result of verifying the audit hash chain."""

    ok: bool
    events: int
    first_bad_seq: int | None = None
