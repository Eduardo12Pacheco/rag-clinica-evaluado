"""Application ports (``typing.Protocol``) and cross-layer storage records.

Ports are the only contract the application layer knows. They live in
``application`` because that is where use cases are written; concrete adapters
(SQLAlchemy, FTS5, sqlite-vec, Ollama, HTTP, CLI) implement them. Records that
cross the storage boundary are frozen pydantic models so a typo in a column
mapping fails loudly instead of leaking a ``None`` into the graph.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from clinic_rag.domain.models import (
    ChainStatus,
    Classification,
    DocumentSummary,
    EmbeddingProfile,
    RetrievedChunk,
    Role,
    SentenceVerdict,
    TokenUsage,
)


class StorageRecord(BaseModel):
    """Base class for frozen records exchanged with adapters."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Hit(StorageRecord):
    """One index hit: the SQLite chunk rowid and its comparable score."""

    chunk_rowid: int
    score: float


class ChunkRecord(StorageRecord):
    """A persisted chunk with enough provenance for retrieval and citations."""

    chunk_rowid: int
    chunk_id: str
    document_id: str
    doc_title: str = ""
    source_type: str = ""
    version: int
    ordinal: int
    text: str
    index_text: str
    start: int
    end: int
    heading_path: tuple[str, ...] = ()
    page: int | None = None
    classification: Classification
    clearance: int
    token_estimate: int = 0
    risk_flags: list[str] = Field(default_factory=list)
    chunker: str = ""
    content_hash: str = ""
    created_at: str = ""

    def to_retrieved(self) -> RetrievedChunk:
        """Convert the storage row into the domain retrieval model."""
        return RetrievedChunk(
            chunk_id=self.chunk_id,
            doc_id=self.document_id,
            doc_title=self.doc_title or self.document_id,
            version=self.version,
            ordinal=self.ordinal,
            heading_path=self.heading_path,
            text=self.text,
            index_text=self.index_text,
            start=self.start,
            end=self.end,
            page=self.page,
            classification=self.classification,
            risk_flags=self.risk_flags,
        )


class DocumentRecord(StorageRecord):
    """Current state of a document row."""

    id: str
    title: str
    classification: Classification
    source_type: str
    source_path: str | None = None
    status: str = "active"
    current_version: int = 1
    content_hash: str = ""
    doc_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str = ""
    updated_at: str = ""
    deleted_at: str | None = None


class VersionRecord(StorageRecord):
    """One immutable version row."""

    id: int
    document_id: str
    version: int
    content_hash: str
    classification: Classification
    title: str
    parser: str
    parser_version: str
    text_length: int
    canonical_text: str
    is_current: bool
    created_at: str


class DocumentFilters(StorageRecord):
    """Filters for the document list; a role can only narrow its clearance."""

    role: Role | None = None
    classification: Classification | None = None
    status: str | None = None
    query: str | None = None
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class ChunkInsert(StorageRecord):
    """A chunk to persist in one ingestion transaction."""

    chunk_id: str
    ordinal: int
    text: str
    index_text: str
    start: int
    end: int
    heading_path: tuple[str, ...] = ()
    page: int | None = None
    classification: Classification
    token_estimate: int = 0
    risk_flags: list[str] = Field(default_factory=list)
    chunker: str = ""
    content_hash: str = ""


class EmbeddingInsert(StorageRecord):
    """A vector to persist for a chunk that is being ingested."""

    chunk_id: str
    profile: EmbeddingProfile
    vector: tuple[float, ...]


class EmbeddingWrite(StorageRecord):
    """A vector to persist for an existing chunk rowid."""

    chunk_rowid: int
    vector: tuple[float, ...]
    clearance: int


class IngestPlan(StorageRecord):
    """Everything needed to persist one document version atomically."""

    document_id: str
    title: str
    classification: Classification
    source_type: str
    source_path: str | None = None
    content_hash: str
    action: Literal["added", "updated", "quarantined"]
    version: int
    canonical_text: str
    created_at: str
    parser: str = "markdown"
    parser_version: str = "1"
    status: Literal["active", "quarantined"] = "active"
    doc_metadata: dict[str, Any] = Field(default_factory=dict)
    chunks: list[ChunkInsert] = Field(default_factory=list)
    embeddings: list[EmbeddingInsert] = Field(default_factory=list)


class IngestOutcome(StorageRecord):
    """Result of persisting one document version."""

    doc_id: str
    action: Literal["added", "updated", "unchanged", "quarantined", "failed"]
    version: int
    n_chunks: int
    warnings: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)


class ConversationTurn(StorageRecord):
    """One redacted question/answer pair stored for follow-up context."""

    idx: int
    question_redacted: str
    answer_redacted: str
    status: str = "answered"
    trace_id: str = ""
    created_at: str = ""


class TraceRecord(StorageRecord):
    """A run trace row; ``data`` holds nodes, LLM calls, retrieval and guard stats."""

    id: str
    ts: str
    run_id: str
    role: Role
    channel: str = "sdk"
    question_redacted: str = ""
    status: str = "answered"
    duration_ms: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    data: dict[str, Any] = Field(default_factory=dict)


class TraceFilters(StorageRecord):
    """Filters for the trace list."""

    status: str | None = None
    role: Role | None = None
    channel: str | None = None
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class AuditEvent(StorageRecord):
    """One hash-chained audit row."""

    seq: int
    ts: str
    actor: str
    event: str
    subject: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    prev_hash: str
    hash: str


class AuditFilters(StorageRecord):
    """Filters for the audit list."""

    actor: str | None = None
    event: str | None = None
    since: str | None = None
    until: str | None = None
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


class JudgedSentence(StorageRecord):
    """One answer sentence plus the context texts cited by it."""

    index: int
    text: str
    cited_texts: list[str] = Field(default_factory=list)


class AnswerVerdict(StorageRecord):
    """Judge verdict for a whole answer."""

    correct: bool
    completeness: float = Field(default=0.0, ge=0.0, le=1.0)
    reason: str = ""


class ModelStatus(StorageRecord):
    """Status of one downloadable model."""

    downloaded: bool = False
    available: bool = False
    bytes: int = 0
    variant: str = ""
    detail: str = ""


class RerankerFiles(StorageRecord):
    """Paths of the downloaded reranker files."""

    tokenizer: Path
    model: Path


class LlmTask(StrEnum):
    """Structured LLM task name, also the first line of every system prompt."""

    CLASSIFY = "classify"
    REWRITE = "rewrite"
    GRADE = "grade"
    REQUE = "requery"
    GENERATE = "generate"
    JUDGE_GROUNDEDNESS = "judge_groundedness"
    JUDGE_ANSWER = "judge_answer"


@dataclass(frozen=True)
class JsonRequest[T: BaseModel]:
    """A typed JSON-in/JSON-out request to a chat model."""

    task: LlmTask
    system: str
    user_json: dict[str, Any]
    schema: type[T]
    max_tokens: int = 768


@dataclass(frozen=True)
class JsonResult[T: BaseModel]:
    """A validated JSON response plus usage and latency."""

    value: T
    usage: TokenUsage
    latency_ms: float
    raw: str


class ClockPort(Protocol):
    """Wall clock; tests and demos inject a frozen implementation."""

    def now(self) -> datetime:
        """Return the current time (timezone-aware in production)."""
        ...


class IdGenerator(Protocol):
    """Source of time-ordered run identifiers."""

    def new_run_id(self) -> str:
        """Return a new run id."""
        ...


class EmbeddingsPort(Protocol):
    """Embedding model adapter."""

    @property
    def profile(self) -> EmbeddingProfile:
        """Identity of the loaded embedding model."""
        ...

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a batch of documents."""
        ...

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query."""
        ...


class ChatModelPort(Protocol):
    """Chat model adapter that only speaks validated JSON."""

    @property
    def name(self) -> str:
        """Human-readable model name used in traces."""
        ...

    def complete_json[T: BaseModel](self, request: JsonRequest[T]) -> JsonResult[T]:
        """Run one structured task and validate its output."""
        ...


class RerankerPort(Protocol):
    """Optional cross-encoder reranker."""

    @property
    def name(self) -> str:
        """Human-readable reranker name."""
        ...

    def rerank(self, query: str, passages: Sequence[str]) -> list[float]:
        """Return one relevance score per passage."""
        ...


class JudgePort(Protocol):
    """Groundedness and answer judges."""

    def judge_groundedness(self, sentences: Sequence[JudgedSentence]) -> list[SentenceVerdict]:
        """Return a support verdict per sentence."""
        ...

    def judge_answer(
        self,
        question: str,
        answer: str,
        key_facts: Sequence[str],
        context: Sequence[str],
    ) -> AnswerVerdict:
        """Return an overall answer verdict."""
        ...


class ParserPort(Protocol):
    """Document parser for one or more suffixes."""

    @property
    def suffixes(self) -> tuple[str, ...]:
        """Lower-case suffixes handled by this parser."""
        ...

    def parse(self, data: bytes, filename: str) -> Any:
        """Return a ``ParsedDocument`` for the raw bytes."""
        ...


class ParserRegistryPort(Protocol):
    """Resolve a filename suffix to a parser adapter."""

    def for_filename(self, filename: str) -> ParserPort:
        """Return the parser for ``filename`` or raise ``ParseError``."""
        ...


class SidecarReaderPort(Protocol):
    """Read optional sidecar metadata next to a source file."""

    def load(self, path: Path) -> dict[str, Any]:
        """Return ``id``/``title``/``classification`` when present."""
        ...


class LexicalIndexPort(Protocol):
    """FTS5 BM25 index."""

    def index_chunks(self, rows: Sequence[ChunkRecord]) -> None:
        """Insert or replace chunks in the lexical index."""
        ...

    def delete_chunks(self, chunk_rowids: Sequence[int]) -> None:
        """Delete chunks from the lexical index."""
        ...

    def search(self, tokens: Sequence[str], limit: int, max_clearance: int) -> list[Hit]:
        """Return BM25 hits readable at ``max_clearance``."""
        ...

    def document_frequency(self, token: str) -> int:
        """Return the number of documents containing an analyzed token."""
        ...

    def count(self) -> int:
        """Return the number of indexed chunks."""
        ...


class VectorIndexPort(Protocol):
    """Vector index over one embedding profile."""

    @property
    def backend(self) -> Literal["sqlite-vec", "bruteforce"]:
        """Active vector backend."""
        ...

    def ensure(self, profile: EmbeddingProfile) -> None:
        """Create the derived index for a profile when needed."""
        ...

    def upsert(self, profile: EmbeddingProfile, rows: Sequence[EmbeddingWrite]) -> None:
        """Insert or replace vectors."""
        ...

    def delete(self, profile: EmbeddingProfile, chunk_rowids: Sequence[int]) -> None:
        """Delete vectors by chunk rowid."""
        ...

    def search(
        self,
        profile: EmbeddingProfile,
        vector: Sequence[float],
        limit: int,
        max_clearance: int,
    ) -> list[Hit]:
        """Return nearest-neighbour hits readable at ``max_clearance``."""
        ...

    def rebuild(self, profile: EmbeddingProfile) -> int:
        """Rebuild the derived index from ``chunk_embeddings``; return row count."""
        ...


class DocumentStore(Protocol):
    """Documents, versions, chunks and embeddings."""

    def get_document(self, doc_id: str) -> DocumentRecord | None:
        """Return one document row."""
        ...

    def list_documents(self, filters: DocumentFilters | None = None) -> list[DocumentSummary]:
        """Return role-filtered document summaries."""
        ...

    def count_documents(self, filters: DocumentFilters | None = None) -> int:
        """Return the total number of documents matching the filters."""
        ...

    def current_version(self, doc_id: str) -> VersionRecord | None:
        """Return the highest version row of a document."""
        ...

    def get_version(self, doc_id: str, version: int) -> VersionRecord | None:
        """Return one version row."""
        ...

    def list_versions(self, doc_id: str) -> list[VersionRecord]:
        """Return every version of a document, newest first."""
        ...

    def save_ingest(self, plan: IngestPlan) -> IngestOutcome:
        """Persist one document version and its chunks atomically."""
        ...

    def delete_document(self, doc_id: str) -> bool:
        """Remove chunks and indexes, keeping version history."""
        ...

    def release_quarantined(
        self,
        doc_id: str,
        *,
        chunks: Sequence[ChunkInsert],
        embeddings: Sequence[EmbeddingInsert],
        created_at: str,
    ) -> IngestOutcome:
        """Index a quarantined document's current version without a new version row."""
        ...

    def list_chunks(self, doc_id: str, *, version: int | None = None) -> list[ChunkRecord]:
        """Return the chunks of a document version ordered by ordinal."""
        ...

    def get_chunk(self, chunk_id: str) -> ChunkRecord | None:
        """Return one chunk by its stable id."""
        ...

    def chunks_by_rowids(self, chunk_rowids: Sequence[int]) -> list[ChunkRecord]:
        """Return chunks by rowid, preserving the input order."""
        ...

    def internal_chunks(self) -> list[ChunkRecord]:
        """Return every internal chunk (leak-detector input)."""
        ...

    def public_chunks(self) -> list[ChunkRecord]:
        """Return every public chunk (leak-detector input)."""
        ...

    def all_chunk_texts(self) -> list[str]:
        """Return the text of every persisted chunk."""
        ...

    def index_revision(self) -> tuple[int, int]:
        """Return ``(chunk_count, max_chunk_rowid)`` for cache invalidation."""
        ...

    def missing_embeddings(self, profile: EmbeddingProfile) -> list[ChunkRecord]:
        """Return chunks without a vector for a profile."""
        ...

    def save_embeddings(self, profile: EmbeddingProfile, rows: Sequence[EmbeddingWrite]) -> int:
        """Persist vectors and mirror them into the derived index."""
        ...


class ConversationStorePort(Protocol):
    """Redacted conversation turns used as follow-up context."""

    def append_turn(
        self,
        conversation_id: str,
        turn: ConversationTurn,
        *,
        role: Role = Role.PATIENT,
        channel: str = "sdk",
    ) -> None:
        """Append one turn, creating the conversation when needed."""
        ...

    def history(self, conversation_id: str, n: int = 3) -> list[ConversationTurn]:
        """Return the last ``n`` turns in chronological order."""
        ...


class AuditLogPort(Protocol):
    """Append-only hash-chained audit log."""

    def append(
        self,
        actor: str,
        event: str,
        subject: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> AuditEvent:
        """Append one event and return the stored row."""
        ...

    def list(self, filters: AuditFilters | None = None) -> list[AuditEvent]:
        """Return events in ascending sequence order."""
        ...

    def count(self) -> int:
        """Return the number of events."""
        ...

    def verify(self) -> ChainStatus:
        """Verify the whole hash chain."""
        ...


class TraceStorePort(Protocol):
    """Local run traces."""

    def save(self, trace: TraceRecord) -> None:
        """Insert or replace one trace."""
        ...

    def get(self, trace_id: str) -> TraceRecord | None:
        """Return one trace."""
        ...

    def list(self, filters: TraceFilters | None = None) -> list[TraceRecord]:
        """Return traces, newest first."""
        ...


class DatasetRepository(Protocol):
    """Bundled evaluation data (golden set, facts, calibration, experiment specs)."""

    def load_golden(self, version: str = "v1") -> Any:
        """Load the golden dataset."""
        ...

    def load_facts(self) -> Any:
        """Load the facts contract."""
        ...

    def load_calibration(self) -> Any:
        """Load the judge calibration set."""
        ...

    def load_experiment_spec(self, name_or_path: str) -> Any:
        """Load a named preset or a YAML experiment spec."""
        ...


class ReportStore(Protocol):
    """JSON/Markdown report persistence for evaluation and experiments."""

    def write_json(self, path: str | Path, obj: Any) -> Path:
        """Write a JSON document."""
        ...

    def write_text(self, path: str | Path, text: str) -> Path:
        """Write a text document."""
        ...

    def list_runs(self, kind: str) -> list[Path]:
        """List stored runs of one kind."""
        ...

    def read(self, path: str | Path) -> Any:
        """Read a JSON document."""
        ...


class ModelStore(Protocol):
    """Downloadable reranker model store with checksum verification."""

    def status(self) -> ModelStatus:
        """Return the current model status."""
        ...

    def pull(self, progress_cb: Callable[[int, int], None] | None = None) -> RerankerFiles:
        """Download the model files, verifying their SHA-256."""
        ...

    def paths(self) -> RerankerFiles:
        """Return the expected file paths."""
        ...


__all__ = [
    "AnswerVerdict",
    "AuditEvent",
    "AuditFilters",
    "AuditLogPort",
    "ChatModelPort",
    "ChunkInsert",
    "ChunkRecord",
    "ClockPort",
    "ConversationStorePort",
    "ConversationTurn",
    "DatasetRepository",
    "DocumentFilters",
    "DocumentRecord",
    "DocumentStore",
    "EmbeddingInsert",
    "EmbeddingProfile",
    "EmbeddingWrite",
    "EmbeddingsPort",
    "Hit",
    "IdGenerator",
    "IngestOutcome",
    "IngestPlan",
    "JsonRequest",
    "JsonResult",
    "JudgePort",
    "JudgedSentence",
    "LexicalIndexPort",
    "LlmTask",
    "ModelStatus",
    "ModelStore",
    "ParserPort",
    "ReportStore",
    "RerankerFiles",
    "RerankerPort",
    "StorageRecord",
    "TraceFilters",
    "TraceRecord",
    "TraceStorePort",
    "VectorIndexPort",
    "VersionRecord",
]
