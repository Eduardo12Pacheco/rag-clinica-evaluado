"""Ingestion service: parse, validate, chunk, scan, embed and version (D19, D20)."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from clinic_rag.application.ports import (
    AuditLogPort,
    ChunkInsert,
    ClockPort,
    DocumentRecord,
    DocumentStore,
    EmbeddingInsert,
    EmbeddingsPort,
    IngestOutcome,
    IngestPlan,
    ParserRegistryPort,
    SidecarReaderPort,
    VersionRecord,
)
from clinic_rag.config import Settings
from clinic_rag.domain.chunking import index_text_for, make_chunker
from clinic_rag.domain.documents import (
    extract_headings,
    fallback_title,
    sanitize_filename,
    validate_classification,
)
from clinic_rag.domain.errors import (
    ClinicRagError,
    EmbeddingUnavailable,
    FileTooLarge,
    NotSeeded,
    ParseError,
)
from clinic_rag.domain.guardrails import scan_document_text
from clinic_rag.domain.ids import chunk_id as make_chunk_id
from clinic_rag.domain.ids import slugify
from clinic_rag.domain.models import (
    ChunkDraft,
    Classification,
    IngestReport,
    ParsedDocument,
)
from clinic_rag.domain.time import iso_timestamp

MAX_FILE_BYTES = 20 * 1024 * 1024
EMBED_BATCH_SIZE = 16
SIDECAR_SUFFIX = ".meta.yaml"
ACTOR = "ingest"


def content_hash(classification: Classification, title: str, canonical_text: str) -> str:
    """Return the idempotency hash of one canonical document version (D20)."""
    payload = f"{classification.value}\n{title}\n{canonical_text}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class IngestService:
    """Turn files into versioned, classified and indexed documents."""

    def __init__(  # noqa: PLR0913
        self,
        *,
        store: DocumentStore,
        embeddings: EmbeddingsPort,
        audit: AuditLogPort,
        clock: ClockPort,
        settings: Settings,
        registry: ParserRegistryPort,
        sidecar_reader: SidecarReaderPort,
    ) -> None:
        self._store = store
        self._embeddings = embeddings
        self._audit = audit
        self._clock = clock
        self._settings = settings
        self._registry = registry
        self._sidecar = sidecar_reader
        self._chunker = make_chunker(settings.chunker)

    # ------------------------------------------------------------------- public
    def ingest_bytes(  # noqa: PLR0913
        self,
        data: bytes,
        filename: str,
        *,
        classification: str | Classification | None = None,
        doc_id: str | None = None,
        title: str | None = None,
        allow_flagged: bool = False,
        source_path: str | None = None,
        clock: ClockPort | None = None,
    ) -> IngestOutcome:
        """Ingest raw bytes from one file and return its outcome."""
        if len(data) > MAX_FILE_BYTES:
            raise FileTooLarge(
                f"{filename}: {len(data)} bytes exceeds the {MAX_FILE_BYTES}-byte limit"
            )
        try:
            clean_name = sanitize_filename(filename)
        except ValueError as exc:
            raise ParseError(str(exc)) from exc
        parser = self._registry.for_filename(clean_name)
        parsed = parser.parse(data, clean_name)
        front = self._front_matter(parsed)
        resolved_classification, warnings = self._resolve_classification(classification, parsed)
        resolved_title = self._resolve_title(title, parsed)
        resolved_doc_id = self._resolve_doc_id(doc_id, parsed, clean_name)
        digest = content_hash(resolved_classification, resolved_title, parsed.text)
        now = iso_timestamp((clock or self._clock).now())

        document = self._store.get_document(resolved_doc_id)
        current = self._store.current_version(resolved_doc_id)
        same_hash = (
            document is not None
            and document.status != "deleted"
            and current is not None
            and current.content_hash == digest
        )
        if same_hash and document is not None and current is not None:
            if document.status == "quarantined":
                if allow_flagged:
                    return self._release_parsed(
                        document,
                        current_version=current,
                        parsed=parsed,
                        title=resolved_title,
                        classification=resolved_classification,
                        warnings=warnings,
                        source_path=source_path,
                    )
                return IngestOutcome(
                    doc_id=resolved_doc_id,
                    action="quarantined",
                    version=current.version,
                    n_chunks=0,
                    warnings=warnings,
                    risk_flags=["prompt_injection"],
                )
            return IngestOutcome(
                doc_id=resolved_doc_id,
                action="unchanged",
                version=current.version,
                n_chunks=len(self._store.list_chunks(resolved_doc_id)),
                warnings=warnings,
            )

        drafts = self._chunker.chunk(parsed)
        if not drafts:
            raise ParseError(f"{clean_name}: parser produced no chunkable text")
        flagged = self._flagged_ordinals(drafts)
        version = (current.version + 1) if current is not None else 1
        action = "added" if document is None else "updated"
        if flagged and self._settings.quarantine_injections and not allow_flagged:
            plan = IngestPlan(
                document_id=resolved_doc_id,
                title=resolved_title,
                classification=resolved_classification,
                source_type=parsed.source_type,
                source_path=source_path,
                content_hash=digest,
                action="quarantined",
                version=version,
                canonical_text=parsed.text,
                created_at=now,
                parser=parsed.source_type,
                status="quarantined",
                doc_metadata=self._document_metadata(parsed, front, clean_name),
                chunks=[],
                embeddings=[],
            )
            self._store.save_ingest(plan)
            self._audit.append(
                ACTOR,
                "ingest.quarantined",
                resolved_doc_id,
                {
                    "version": version,
                    "flagged_chunks": len(flagged),
                    "classification": resolved_classification.value,
                },
            )
            return IngestOutcome(
                doc_id=resolved_doc_id,
                action="quarantined",
                version=version,
                n_chunks=0,
                warnings=warnings,
                risk_flags=["prompt_injection"],
            )

        chunks, embeddings = self._build_chunks(
            parsed,
            document_id=resolved_doc_id,
            version=version,
            classification=resolved_classification,
            flagged=flagged,
        )
        plan = IngestPlan(
            document_id=resolved_doc_id,
            title=resolved_title,
            classification=resolved_classification,
            source_type=parsed.source_type,
            source_path=source_path,
            content_hash=digest,
            action=action,
            version=version,
            canonical_text=parsed.text,
            created_at=now,
            parser=parsed.source_type,
            status="active",
            doc_metadata=self._document_metadata(parsed, front, clean_name),
            chunks=chunks,
            embeddings=embeddings,
        )
        outcome = self._store.save_ingest(plan)
        self._audit.append(
            ACTOR,
            "ingest.document",
            resolved_doc_id,
            {
                "action": action,
                "version": version,
                "n_chunks": len(chunks),
                "classification": resolved_classification.value,
                "source_type": parsed.source_type,
                "flagged_chunks": len(flagged),
            },
        )
        return IngestOutcome(
            doc_id=outcome.doc_id,
            action=outcome.action,
            version=outcome.version,
            n_chunks=outcome.n_chunks,
            warnings=warnings,
            risk_flags=outcome.risk_flags,
        )

    def ingest_path(  # noqa: PLR0913
        self,
        path: str | Path,
        *,
        classification: str | Classification | None = None,
        doc_id: str | None = None,
        title: str | None = None,
        allow_flagged: bool = False,
        clock: ClockPort | None = None,
    ) -> IngestReport:
        """Ingest one file or a directory tree deterministically (sorted paths)."""
        source = Path(path)
        if not source.exists():
            raise ParseError(f"{source}: no such file or directory")
        files = (
            sorted(item for item in source.rglob("*") if item.is_file())
            if source.is_dir()
            else [source]
        )
        counts = {"added": 0, "updated": 0, "unchanged": 0, "quarantined": 0, "failed": 0}
        warnings: list[str] = []
        for file_path in files:
            if file_path.name.endswith(SIDECAR_SUFFIX):
                continue
            try:
                sidecar = self._sidecar.load(file_path)
                if file_path.stat().st_size > MAX_FILE_BYTES:
                    raise FileTooLarge(
                        f"{file_path.name}: file exceeds the {MAX_FILE_BYTES}-byte limit"
                    )
                outcome = self.ingest_bytes(
                    file_path.read_bytes(),
                    file_path.name,
                    classification=classification
                    if classification is not None
                    else sidecar.get("classification"),
                    doc_id=doc_id if doc_id is not None else sidecar.get("id"),
                    title=title if title is not None else sidecar.get("title"),
                    allow_flagged=allow_flagged,
                    source_path=str(file_path),
                    clock=clock,
                )
            except (ClinicRagError, OSError) as exc:
                counts["failed"] += 1
                warnings.append(f"{file_path.name}: {exc}")
                continue
            if outcome.action in counts:
                counts[outcome.action] += 1
            warnings.extend(outcome.warnings)
        return IngestReport(**counts, warnings=warnings)

    def delete(self, doc_id: str) -> bool:
        """Delete a document's chunks and indexes while keeping version history."""
        deleted = self._store.delete_document(doc_id)
        if deleted:
            self._audit.append(ACTOR, "doc.delete", doc_id, {"doc_id": doc_id})
        return deleted

    def release(self, doc_id: str) -> IngestOutcome:
        """Release a quarantined document with the current chunker and embeddings."""
        document = self._store.get_document(doc_id)
        version = self._store.current_version(doc_id)
        if document is None or version is None:
            raise NotSeeded(f"document {doc_id!r} does not exist")
        if document.status != "quarantined":
            return IngestOutcome(
                doc_id=doc_id,
                action="unchanged",
                version=version.version,
                n_chunks=len(self._store.list_chunks(doc_id)),
            )
        parsed = ParsedDocument(
            doc_id=doc_id,
            title=version.title,
            text=version.canonical_text,
            headings=extract_headings(version.canonical_text),
            metadata={"title": version.title, "classification": version.classification.value},
            source_type=document.source_type,
        )
        return self._release_parsed(
            document,
            current_version=version,
            parsed=parsed,
            title=version.title,
            classification=version.classification,
            warnings=[],
            source_path=document.source_path,
        )

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _front_matter(parsed: ParsedDocument) -> dict[str, Any]:
        value = parsed.metadata.get("front_matter")
        return dict(value) if isinstance(value, dict) else {}

    def _resolve_classification(
        self,
        explicit: str | Classification | None,
        parsed: ParsedDocument,
    ) -> tuple[Classification, list[str]]:
        warnings: list[str] = []
        raw: str | Classification | None = explicit
        if raw is None:
            raw = parsed.metadata.get("classification")
        if raw is None:
            warnings.append(
                f"{parsed.title}: missing classification; defaulted to internal (fail-safe)"
            )
            return Classification.INTERNAL, warnings
        resolved = validate_classification(raw.value if isinstance(raw, Classification) else raw)
        if resolved is None:  # pragma: no cover - guarded by the branch above
            return Classification.INTERNAL, warnings
        return resolved, warnings

    @staticmethod
    def _resolve_title(explicit: str | None, parsed: ParsedDocument) -> str:
        if explicit and explicit.strip():
            return explicit.strip()
        if parsed.title.strip():
            return parsed.title.strip()
        return fallback_title(parsed.doc_id or "documento")

    def _resolve_doc_id(self, explicit: str | None, parsed: ParsedDocument, filename: str) -> str:
        raw = explicit or parsed.doc_id or parsed.metadata.get("doc_id")
        if not raw:
            raw = Path(filename).stem
        candidate = slugify(str(raw)) if raw else ""
        if not candidate:
            raise ParseError(f"{parsed.title}: cannot derive a document id")
        return candidate

    def _document_metadata(
        self, parsed: ParsedDocument, front: dict[str, Any], filename: str
    ) -> dict[str, Any]:
        return {
            "filename": filename,
            "title": parsed.title,
            "has_front_matter": bool(parsed.metadata.get("has_front_matter")),
            "front_matter": front,
            "pages": [span.model_dump(mode="json") for span in parsed.pages],
        }

    def _flagged_ordinals(self, drafts: Sequence[ChunkDraft]) -> set[int]:
        flagged: set[int] = set()
        for ordinal, draft in enumerate(drafts):
            if scan_document_text(draft.text):
                flagged.add(ordinal)
        return flagged

    def _build_chunks(
        self,
        parsed: ParsedDocument,
        *,
        document_id: str,
        version: int,
        classification: Classification,
        flagged: set[int],
    ) -> tuple[list[ChunkInsert], list[EmbeddingInsert]]:
        drafts = self._chunker.chunk(parsed)
        chunks: list[ChunkInsert] = []
        for ordinal, draft in enumerate(drafts):
            index_text = index_text_for(
                parsed.title,
                draft.heading_path,
                draft.text,
                context_header=self._chunker.config.context_header,
            )
            chunks.append(
                ChunkInsert(
                    chunk_id=make_chunk_id(document_id, version, ordinal, draft.text),
                    ordinal=ordinal,
                    text=draft.text,
                    index_text=index_text,
                    start=draft.start,
                    end=draft.end,
                    heading_path=draft.heading_path,
                    page=draft.page,
                    classification=classification,
                    token_estimate=max(1, len(draft.text) // 4),
                    risk_flags=["prompt_injection"] if ordinal in flagged else [],
                    chunker=self._chunker.config_id,
                    content_hash=content_hash(classification, "", draft.text),
                )
            )
        vectors = self._embed([chunk.index_text for chunk in chunks])
        embeddings = [
            EmbeddingInsert(
                chunk_id=chunk.chunk_id, profile=self._embeddings.profile, vector=tuple(vector)
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
        return chunks, embeddings

    def _embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), EMBED_BATCH_SIZE):
            batch = list(texts[start : start + EMBED_BATCH_SIZE])
            result = self._embeddings.embed_documents(batch)
            if len(result) != len(batch):
                raise EmbeddingUnavailable(
                    f"embedding adapter returned {len(result)} vectors for {len(batch)} texts"
                )
            vectors.extend(result)
        return vectors

    def _release_parsed(  # noqa: PLR0913
        self,
        document: DocumentRecord,
        *,
        current_version: VersionRecord,
        parsed: ParsedDocument,
        title: str,
        classification: Classification,
        warnings: list[str],
        source_path: str | None,
    ) -> IngestOutcome:
        drafts = self._chunker.chunk(parsed)
        if not drafts:
            raise ParseError(f"{document.id}: parser produced no chunkable text")
        flagged = self._flagged_ordinals(drafts)
        chunks, embeddings = self._build_chunks(
            parsed,
            document_id=document.id,
            version=current_version.version,
            classification=classification,
            flagged=flagged,
        )
        now = iso_timestamp(self._clock.now())
        outcome = self._store.release_quarantined(
            document.id,
            chunks=chunks,
            embeddings=embeddings,
            created_at=now,
        )
        self._audit.append(
            ACTOR,
            "ingest.document",
            document.id,
            {
                "action": "released",
                "version": current_version.version,
                "n_chunks": len(chunks),
                "classification": classification.value,
                "source_path": source_path,
            },
        )
        return IngestOutcome(
            doc_id=document.id,
            action="updated",
            version=outcome.version,
            n_chunks=outcome.n_chunks,
            warnings=warnings,
            risk_flags=outcome.risk_flags,
        )


__all__ = [
    "EMBED_BATCH_SIZE",
    "MAX_FILE_BYTES",
    "SIDECAR_SUFFIX",
    "IngestService",
    "content_hash",
]
