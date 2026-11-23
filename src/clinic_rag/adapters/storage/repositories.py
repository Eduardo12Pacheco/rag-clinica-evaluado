"""SQL repositories for documents, chunks, embeddings and conversations (D20, D21).

``save_ingest`` is the important method: it writes the document row, the new
version, the replacement chunks, FTS rows, embeddings and derived vec0 rows in
one SQLite transaction. A failure anywhere rolls the whole replacement back, so
the previous version's chunks and indexes remain intact.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, insert, select, update
from sqlalchemy.engine import Connection, Engine, RowMapping
from sqlalchemy.sql import ColumnElement

from clinic_rag.adapters.storage.clock import SystemClock, iso_timestamp
from clinic_rag.adapters.storage.lexical_index import delete_fts_rows, write_fts_rows
from clinic_rag.adapters.storage.tables import (
    ChunkEmbeddingRow,
    ChunkRow,
    ConversationRow,
    ConversationTurnRow,
    DocumentRow,
    DocumentVersionRow,
)
from clinic_rag.adapters.storage.vector_index import (
    delete_profile_embeddings,
    ensure_profile,
    write_embedding_rows,
)
from clinic_rag.application.ports import (
    ChunkInsert,
    ChunkRecord,
    ClockPort,
    ConversationStorePort,
    ConversationTurn,
    DocumentFilters,
    DocumentRecord,
    DocumentStore,
    EmbeddingInsert,
    EmbeddingProfile,
    EmbeddingWrite,
    IngestOutcome,
    IngestPlan,
    LexicalIndexPort,
    VectorIndexPort,
    VersionRecord,
)
from clinic_rag.domain.access import AccessPolicy, clearance_of
from clinic_rag.domain.models import Classification, DocumentSummary, Role


def _json_list(value: Any) -> tuple[str, ...]:
    return tuple(str(item) for item in value or [])


def _chunk_from(row: RowMapping, doc_title: str = "") -> ChunkRecord:
    return ChunkRecord(
        chunk_rowid=int(row["id"]),
        chunk_id=str(row["chunk_id"]),
        document_id=str(row["document_id"]),
        doc_title=doc_title or str(row.get("title", "")),
        source_type=str(row.get("source_type", "")),
        version=int(row["version"]),
        ordinal=int(row["ordinal"]),
        text=str(row["text"]),
        index_text=str(row["index_text"]),
        start=int(row["start_char"]),
        end=int(row["end_char"]),
        heading_path=_json_list(row["heading_path"]),
        page=int(row["page"]) if row["page"] is not None else None,
        classification=Classification(str(row["classification"])),
        clearance=int(row["clearance"]),
        token_estimate=int(row["token_estimate"]),
        risk_flags=[str(item) for item in row["risk_flags"] or []],
        chunker=str(row["chunker"]),
        content_hash=str(row["content_hash"]),
        created_at=str(row["created_at"]),
    )


def _version_from(row: RowMapping) -> VersionRecord:
    return VersionRecord(
        id=int(row["id"]),
        document_id=str(row["document_id"]),
        version=int(row["version"]),
        content_hash=str(row["content_hash"]),
        classification=Classification(str(row["classification"])),
        title=str(row["title"]),
        parser=str(row["parser"]),
        parser_version=str(row["parser_version"]),
        text_length=int(row["text_length"]),
        canonical_text=str(row["canonical_text"]),
        is_current=bool(row["is_current"]),
        created_at=str(row["created_at"]),
    )


def _document_from(row: RowMapping) -> DocumentRecord:
    return DocumentRecord(
        id=str(row["id"]),
        title=str(row["title"]),
        classification=Classification(str(row["classification"])),
        source_type=str(row["source_type"]),
        source_path=str(row["source_path"]) if row["source_path"] is not None else None,
        status=str(row["status"]),
        current_version=int(row["current_version"]),
        content_hash=str(row["content_hash"]),
        doc_metadata=dict(row["metadata"] or {}),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
        deleted_at=str(row["deleted_at"]) if row["deleted_at"] is not None else None,
    )


def _allowed_classifications(filters: DocumentFilters) -> frozenset[Classification] | None:
    if filters.role is None:
        return None
    allowed = AccessPolicy.allowed(filters.role)
    if filters.classification is not None:
        return frozenset({filters.classification}).intersection(allowed)
    return allowed


def _document_conditions(filters: DocumentFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    allowed = _allowed_classifications(filters)
    if allowed is not None:
        conditions.append(DocumentRow.classification.in_([item.value for item in allowed]))
        if not allowed:
            conditions.append(DocumentRow.id == "__none__")
    if filters.status is not None:
        conditions.append(DocumentRow.status == filters.status)
    if filters.query:
        like = f"%{filters.query}%"
        conditions.append(DocumentRow.id.like(like) | DocumentRow.title.like(like))
    return conditions


class SqlDocumentStore(DocumentStore):
    """SQLAlchemy implementation of ``DocumentStore``."""

    def __init__(
        self,
        engine: Engine,
        *,
        lexical: LexicalIndexPort,
        vector: VectorIndexPort,
        clock: ClockPort | None = None,
    ) -> None:
        self._engine = engine
        self._lexical = lexical
        self._vector = vector
        self._clock = clock or SystemClock()
        self._stem = getattr(lexical, "_stem", True)

    # ----------------------------------------------------------------- documents
    def get_document(self, doc_id: str) -> DocumentRecord | None:
        with self._engine.connect() as conn:
            row = (
                conn.execute(select(DocumentRow).where(DocumentRow.id == doc_id))
                .mappings()
                .one_or_none()
            )
        return _document_from(row) if row is not None else None

    def list_documents(self, filters: DocumentFilters | None = None) -> list[DocumentSummary]:
        filters = filters or DocumentFilters()
        chunk_counts = (
            select(ChunkRow.document_id, func.count().label("n_chunks"))
            .group_by(ChunkRow.document_id)
            .subquery()
        )
        statement = (
            select(DocumentRow, func.coalesce(chunk_counts.c.n_chunks, 0).label("n_chunks"))
            .outerjoin(chunk_counts, chunk_counts.c.document_id == DocumentRow.id)
            .where(*_document_conditions(filters))
            .order_by(DocumentRow.title, DocumentRow.id)
            .offset(filters.offset)
            .limit(filters.limit)
        )
        with self._engine.connect() as conn:
            rows = conn.execute(statement).mappings().all()
        return [
            DocumentSummary(
                id=str(row["id"]),
                title=str(row["title"]),
                classification=Classification(str(row["classification"])),
                status=str(row["status"]),
                source_type=str(row["source_type"]),
                version=int(row["current_version"]),
                n_chunks=int(row["n_chunks"]),
                content_hash=str(row["content_hash"]),
                updated_at=str(row["updated_at"]),
            )
            for row in rows
        ]

    def count_documents(self, filters: DocumentFilters | None = None) -> int:
        filters = filters or DocumentFilters()
        statement = (
            select(func.count()).select_from(DocumentRow).where(*_document_conditions(filters))
        )
        with self._engine.connect() as conn:
            return int(conn.execute(statement).scalar_one())

    # ------------------------------------------------------------------ versions
    def current_version(self, doc_id: str) -> VersionRecord | None:
        with self._engine.connect() as conn:
            row = (
                conn.execute(
                    select(DocumentVersionRow)
                    .where(DocumentVersionRow.document_id == doc_id)
                    .order_by(DocumentVersionRow.version.desc())
                    .limit(1)
                )
                .mappings()
                .one_or_none()
            )
        return _version_from(row) if row is not None else None

    def get_version(self, doc_id: str, version: int) -> VersionRecord | None:
        with self._engine.connect() as conn:
            row = (
                conn.execute(
                    select(DocumentVersionRow).where(
                        DocumentVersionRow.document_id == doc_id,
                        DocumentVersionRow.version == version,
                    )
                )
                .mappings()
                .one_or_none()
            )
        return _version_from(row) if row is not None else None

    def list_versions(self, doc_id: str) -> list[VersionRecord]:
        with self._engine.connect() as conn:
            rows = conn.execute(
                select(DocumentVersionRow)
                .where(DocumentVersionRow.document_id == doc_id)
                .order_by(DocumentVersionRow.version.desc())
            ).mappings()
            return [_version_from(row) for row in rows]

    # ----------------------------------------------------------------- ingestion
    def save_ingest(self, plan: IngestPlan) -> IngestOutcome:
        profiles: dict[str, EmbeddingProfile] = {
            embedding.profile.id: embedding.profile for embedding in plan.embeddings
        }
        for profile in profiles.values():
            self._vector.ensure(profile)
        write_vec = self._vector.backend == "sqlite-vec"

        embeddings_by_profile: dict[str, list[EmbeddingInsert]] = {}
        for embedding in plan.embeddings:
            embeddings_by_profile.setdefault(embedding.profile.id, []).append(embedding)

        with self._engine.begin() as conn:
            existing = (
                conn.execute(select(DocumentRow).where(DocumentRow.id == plan.document_id))
                .mappings()
                .one_or_none()
            )
            values = {
                "title": plan.title,
                "classification": plan.classification.value,
                "source_type": plan.source_type,
                "source_path": plan.source_path,
                "status": plan.status,
                "current_version": plan.version,
                "content_hash": plan.content_hash,
                "metadata": plan.doc_metadata,
                "updated_at": plan.created_at,
                "deleted_at": None,
            }
            if existing is None:
                conn.execute(
                    insert(DocumentRow).values(
                        id=plan.document_id,
                        created_at=plan.created_at,
                        **values,
                    )
                )
            else:
                conn.execute(
                    update(DocumentRow).where(DocumentRow.id == plan.document_id).values(**values)
                )

            old_rowids = [
                int(row[0])
                for row in conn.exec_driver_sql(
                    "SELECT id FROM chunks WHERE document_id = ?", (plan.document_id,)
                ).fetchall()
            ]
            self._delete_chunks(conn, old_rowids, write_vec=write_vec)

            conn.execute(
                update(DocumentVersionRow)
                .where(DocumentVersionRow.document_id == plan.document_id)
                .values(is_current=False)
            )
            conn.execute(
                insert(DocumentVersionRow).values(
                    document_id=plan.document_id,
                    version=plan.version,
                    content_hash=plan.content_hash,
                    classification=plan.classification.value,
                    title=plan.title,
                    parser=plan.parser,
                    parser_version=plan.parser_version,
                    text_length=len(plan.canonical_text),
                    canonical_text=plan.canonical_text,
                    is_current=True,
                    created_at=plan.created_at,
                )
            )

            rowid_by_chunk_id: dict[str, int] = {}
            for chunk in plan.chunks:
                rowid_by_chunk_id[chunk.chunk_id] = self._insert_chunk(conn, plan, chunk)

            for profile_id, items in embeddings_by_profile.items():
                profile = profiles[profile_id]
                rows = [
                    EmbeddingWrite(
                        chunk_rowid=rowid_by_chunk_id[item.chunk_id],
                        vector=item.vector,
                        clearance=clearance_of(plan.classification),
                    )
                    for item in items
                ]
                write_embedding_rows(conn, profile, rows, write_vec=write_vec)

        risk_flags = sorted({flag for chunk in plan.chunks for flag in chunk.risk_flags})
        return IngestOutcome(
            doc_id=plan.document_id,
            action=plan.action,
            version=plan.version,
            n_chunks=len(plan.chunks),
            risk_flags=risk_flags,
        )

    def _insert_chunk(self, conn: Connection, plan: IngestPlan, chunk: ChunkInsert) -> int:
        result = conn.execute(
            insert(ChunkRow).values(
                chunk_id=chunk.chunk_id,
                document_id=plan.document_id,
                version=plan.version,
                ordinal=chunk.ordinal,
                text=chunk.text,
                index_text=chunk.index_text,
                start_char=chunk.start,
                end_char=chunk.end,
                heading_path=list(chunk.heading_path),
                page=chunk.page,
                classification=chunk.classification.value,
                clearance=clearance_of(chunk.classification),
                token_estimate=chunk.token_estimate,
                risk_flags=list(chunk.risk_flags),
                chunker=chunk.chunker,
                content_hash=chunk.content_hash,
                created_at=plan.created_at,
            )
        )
        inserted = result.inserted_primary_key
        if inserted is None:  # pragma: no cover - AUTOINCREMENT always returns a rowid
            raise RuntimeError("chunk insert did not return a rowid")
        rowid = int(inserted[0])
        write_fts_rows(
            conn,
            [(rowid, chunk.index_text, clearance_of(chunk.classification))],
            stem=bool(self._stem),
        )
        return rowid

    def _delete_chunks(
        self, conn: Connection, chunk_rowids: Sequence[int], *, write_vec: bool
    ) -> None:
        if not chunk_rowids:
            return
        delete_fts_rows(conn, chunk_rowids)
        profile_ids = [
            str(row[0])
            for row in conn.exec_driver_sql("SELECT id FROM embedding_profiles").fetchall()
        ]
        for profile_id in profile_ids:
            delete_profile_embeddings(conn, profile_id, chunk_rowids, delete_vec=write_vec)
        placeholders = ", ".join("?" for _ in chunk_rowids)
        conn.exec_driver_sql(
            f"DELETE FROM chunk_embeddings WHERE chunk_rowid IN ({placeholders})",  # noqa: S608
            tuple(chunk_rowids),
        )
        conn.exec_driver_sql(
            f"DELETE FROM chunks WHERE id IN ({placeholders})",  # noqa: S608
            tuple(chunk_rowids),
        )

    # ------------------------------------------------------------------- deletion
    def delete_document(self, doc_id: str) -> bool:
        now = iso_timestamp(self._clock.now())
        write_vec = self._vector.backend == "sqlite-vec"
        with self._engine.begin() as conn:
            existing = (
                conn.execute(select(DocumentRow).where(DocumentRow.id == doc_id))
                .mappings()
                .one_or_none()
            )
            if existing is None:
                return False
            rowids = [
                int(row[0])
                for row in conn.exec_driver_sql(
                    "SELECT id FROM chunks WHERE document_id = ?", (doc_id,)
                ).fetchall()
            ]
            self._delete_chunks(conn, rowids, write_vec=write_vec)
            conn.execute(
                update(DocumentRow)
                .where(DocumentRow.id == doc_id)
                .values(status="deleted", deleted_at=now, updated_at=now)
            )
            conn.execute(
                update(DocumentVersionRow)
                .where(DocumentVersionRow.document_id == doc_id)
                .values(is_current=False)
            )
        return True

    def release_quarantined(
        self,
        doc_id: str,
        *,
        chunks: Sequence[ChunkInsert],
        embeddings: Sequence[EmbeddingInsert],
        created_at: str,
    ) -> IngestOutcome:
        """Index the current quarantined version and mark the document active."""
        profiles: dict[str, EmbeddingProfile] = {
            embedding.profile.id: embedding.profile for embedding in embeddings
        }
        for profile in profiles.values():
            self._vector.ensure(profile)
        write_vec = self._vector.backend == "sqlite-vec"
        embeddings_by_profile: dict[str, list[EmbeddingInsert]] = {}
        for embedding in embeddings:
            embeddings_by_profile.setdefault(embedding.profile.id, []).append(embedding)

        with self._engine.begin() as conn:
            row = (
                conn.execute(select(DocumentRow).where(DocumentRow.id == doc_id))
                .mappings()
                .one_or_none()
            )
            if row is None:
                raise ValueError(f"document {doc_id!r} does not exist")
            plan = IngestPlan(
                document_id=doc_id,
                title=str(row["title"]),
                classification=Classification(str(row["classification"])),
                source_type=str(row["source_type"]),
                source_path=str(row["source_path"]) if row["source_path"] is not None else None,
                content_hash=str(row["content_hash"]),
                action="updated",
                version=int(row["current_version"]),
                canonical_text="",
                created_at=created_at,
                status="active",
                chunks=list(chunks),
                embeddings=list(embeddings),
            )
            old_rowids = [
                int(item[0])
                for item in conn.exec_driver_sql(
                    "SELECT id FROM chunks WHERE document_id = ?", (doc_id,)
                ).fetchall()
            ]
            self._delete_chunks(conn, old_rowids, write_vec=write_vec)
            conn.execute(
                update(DocumentRow)
                .where(DocumentRow.id == doc_id)
                .values(status="active", updated_at=created_at, deleted_at=None)
            )
            rowid_by_chunk_id: dict[str, int] = {}
            for chunk in chunks:
                rowid_by_chunk_id[chunk.chunk_id] = self._insert_chunk(conn, plan, chunk)
            for profile_id, items in embeddings_by_profile.items():
                profile = profiles[profile_id]
                rows = [
                    EmbeddingWrite(
                        chunk_rowid=rowid_by_chunk_id[item.chunk_id],
                        vector=item.vector,
                        clearance=clearance_of(plan.classification),
                    )
                    for item in items
                ]
                write_embedding_rows(conn, profile, rows, write_vec=write_vec)

        risk_flags = sorted({flag for chunk in chunks for flag in chunk.risk_flags})
        return IngestOutcome(
            doc_id=doc_id,
            action="updated",
            version=plan.version,
            n_chunks=len(chunks),
            risk_flags=risk_flags,
        )

    # --------------------------------------------------------------------- chunks
    def list_chunks(self, doc_id: str, *, version: int | None = None) -> list[ChunkRecord]:
        if version is None:
            document = self.get_document(doc_id)
            if document is None:
                return []
            version = document.current_version
        statement = (
            select(ChunkRow, DocumentRow.title, DocumentRow.source_type)
            .join(DocumentRow, DocumentRow.id == ChunkRow.document_id)
            .where(ChunkRow.document_id == doc_id, ChunkRow.version == version)
            .order_by(ChunkRow.ordinal, ChunkRow.id)
        )
        with self._engine.connect() as conn:
            rows = conn.execute(statement).mappings().all()
        return [_chunk_from(row) for row in rows]

    def get_chunk(self, chunk_id: str) -> ChunkRecord | None:
        statement = (
            select(ChunkRow, DocumentRow.title, DocumentRow.source_type)
            .join(DocumentRow, DocumentRow.id == ChunkRow.document_id)
            .where(ChunkRow.chunk_id == chunk_id)
        )
        with self._engine.connect() as conn:
            row = conn.execute(statement).mappings().first()
        return _chunk_from(row) if row is not None else None

    def chunks_by_rowids(self, chunk_rowids: Sequence[int]) -> list[ChunkRecord]:
        if not chunk_rowids:
            return []
        statement = (
            select(ChunkRow, DocumentRow.title, DocumentRow.source_type)
            .join(DocumentRow, DocumentRow.id == ChunkRow.document_id)
            .where(ChunkRow.id.in_(chunk_rowids))
        )
        with self._engine.connect() as conn:
            rows = conn.execute(statement).mappings().all()
        by_rowid = {int(row["id"]): _chunk_from(row) for row in rows}
        return [by_rowid[rowid] for rowid in chunk_rowids if rowid in by_rowid]

    def internal_chunks(self) -> list[ChunkRecord]:
        return self._chunks_by_classification(Classification.INTERNAL)

    def public_chunks(self) -> list[ChunkRecord]:
        return self._chunks_by_classification(Classification.PUBLIC)

    def _chunks_by_classification(self, classification: Classification) -> list[ChunkRecord]:
        statement = (
            select(ChunkRow, DocumentRow.title, DocumentRow.source_type)
            .join(DocumentRow, DocumentRow.id == ChunkRow.document_id)
            .where(ChunkRow.classification == classification.value)
            .order_by(ChunkRow.id)
        )
        with self._engine.connect() as conn:
            rows = conn.execute(statement).mappings().all()
        return [_chunk_from(row) for row in rows]

    def all_chunk_texts(self) -> list[str]:
        with self._engine.connect() as conn:
            return [
                str(row[0]) for row in conn.exec_driver_sql("SELECT text FROM chunks ORDER BY id")
            ]

    def index_revision(self) -> tuple[int, int]:
        with self._engine.connect() as conn:
            row = conn.exec_driver_sql("SELECT count(*), coalesce(max(id), 0) FROM chunks").one()
        return int(row[0]), int(row[1])

    # ------------------------------------------------------------------ embeddings
    def missing_embeddings(self, profile: EmbeddingProfile) -> list[ChunkRecord]:
        statement = (
            select(ChunkRow, DocumentRow.title, DocumentRow.source_type)
            .join(DocumentRow, DocumentRow.id == ChunkRow.document_id)
            .outerjoin(
                ChunkEmbeddingRow,
                (ChunkEmbeddingRow.chunk_rowid == ChunkRow.id)
                & (ChunkEmbeddingRow.profile_id == profile.id),
            )
            .where(ChunkEmbeddingRow.chunk_rowid.is_(None))
            .order_by(ChunkRow.id)
        )
        with self._engine.connect() as conn:
            rows = conn.execute(statement).mappings().all()
        return [_chunk_from(row) for row in rows]

    def save_embeddings(self, profile: EmbeddingProfile, rows: Sequence[EmbeddingWrite]) -> int:
        self._vector.upsert(profile, rows)
        return len(rows)

    def ensure_embedding_profile(self, profile: EmbeddingProfile) -> None:
        """Register a profile without writing vectors (used by ``seed``)."""
        with self._engine.begin() as conn:
            ensure_profile(conn, profile)


class SqlConversationStore(ConversationStorePort):
    """SQLAlchemy implementation of ``ConversationStorePort``."""

    def __init__(self, engine: Engine, *, clock: ClockPort | None = None) -> None:
        self._engine = engine
        self._clock = clock or SystemClock()

    def append_turn(
        self,
        conversation_id: str,
        turn: ConversationTurn,
        *,
        role: Role = Role.PATIENT,
        channel: str = "sdk",
    ) -> None:
        now = iso_timestamp(self._clock.now())
        with self._engine.begin() as conn:
            existing = (
                conn.execute(select(ConversationRow).where(ConversationRow.id == conversation_id))
                .mappings()
                .one_or_none()
            )
            if existing is None:
                conn.execute(
                    insert(ConversationRow).values(
                        id=conversation_id,
                        created_at=now,
                        role=role.value,
                        channel=channel,
                    )
                )
            conn.execute(
                insert(ConversationTurnRow).values(
                    conversation_id=conversation_id,
                    idx=turn.idx,
                    question_redacted=turn.question_redacted,
                    answer_redacted=turn.answer_redacted,
                    status=turn.status,
                    trace_id=turn.trace_id,
                    created_at=turn.created_at or now,
                )
            )

    def history(self, conversation_id: str, n: int = 3) -> list[ConversationTurn]:
        if n <= 0:
            return []
        with self._engine.connect() as conn:
            rows = conn.execute(
                select(ConversationTurnRow)
                .where(ConversationTurnRow.conversation_id == conversation_id)
                .order_by(ConversationTurnRow.idx.desc())
                .limit(n)
            ).mappings()
            turns = [
                ConversationTurn(
                    idx=int(row["idx"]),
                    question_redacted=str(row["question_redacted"]),
                    answer_redacted=str(row["answer_redacted"]),
                    status=str(row["status"]),
                    trace_id=str(row["trace_id"]),
                    created_at=str(row["created_at"]),
                )
                for row in rows
            ]
        return list(reversed(turns))


__all__ = ["SqlConversationStore", "SqlDocumentStore"]
