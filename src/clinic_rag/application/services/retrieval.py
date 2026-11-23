"""Hybrid retrieval with RRF, optional rerank and access enforcement (D9, D10).

Access control is enforced twice: the role's clearance is passed into the FTS5
and vector SQL, and the fused/reranked result is re-checked with
``AccessPolicy.enforce`` before anything leaves the service. A deliberate index
bug therefore raises ``AccessViolation`` and writes an ``access.denied`` audit
event instead of leaking an internal chunk.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Sequence

from pydantic import Field

from clinic_rag.application.ports import (
    AuditLogPort,
    ChunkRecord,
    DocumentStore,
    EmbeddingsPort,
    EmbeddingWrite,
    Hit,
    LexicalIndexPort,
    RerankerPort,
    VectorIndexPort,
)
from clinic_rag.config import Settings
from clinic_rag.domain.access import AccessPolicy
from clinic_rag.domain.errors import AccessViolation, ConfigError, EmbeddingUnavailable
from clinic_rag.domain.fusion import rrf
from clinic_rag.domain.leak import LeakDetector
from clinic_rag.domain.models import (
    Classification,
    DomainModel,
    RetrievalFilters,
    RetrievalMode,
    RetrievedChunk,
    Role,
    ScoreBreakdown,
)
from clinic_rag.domain.text import analyze, fold

EMBED_BATCH_SIZE = 16
MAX_K = 20
ACTOR = "retrieval"
PRICE_INTENTS = (
    "cuanto cuesta",
    "cuanto sale",
    "cuanto cobra",
    "cuanto cobran",
    "precio",
    "costo",
    "tarifa",
)


def _query_hash(query: str) -> str:
    return hashlib.sha256(query.encode("utf-8")).hexdigest()[:16]


class RetrievalResult(DomainModel):
    """Ranked chunks plus the metadata needed by traces and the CLI."""

    query: str
    role: Role
    mode: RetrievalMode
    items: list[RetrievedChunk] = Field(default_factory=list)
    candidate_count: int = 0
    latency_ms: float = 0.0


class RetrievalService:
    """Combine BM25 and vector candidates with RRF and enforce clearance."""

    def __init__(  # noqa: PLR0913
        self,
        *,
        store: DocumentStore,
        lexical: LexicalIndexPort,
        vector: VectorIndexPort,
        embeddings: EmbeddingsPort,
        audit: AuditLogPort,
        settings: Settings,
        reranker: RerankerPort | None = None,
    ) -> None:
        self._store = store
        self._lexical = lexical
        self._vector = vector
        self._embeddings = embeddings
        self._audit = audit
        self._settings = settings
        self._reranker = reranker
        self._leak_detector: LeakDetector | None = None
        self._leak_revision: tuple[int, int] | None = None

    # -------------------------------------------------------------------- public
    def search(  # noqa: PLR0913, PLR0915
        self,
        query: str,
        *,
        role: Role = Role.PATIENT,
        k: int = 5,
        mode: RetrievalMode | str = RetrievalMode.HYBRID,
        rerank: bool | None = None,
        filters: RetrievalFilters | None = None,
    ) -> RetrievalResult:
        """Return the top-``k`` chunks the role may read."""
        started = time.perf_counter()
        strategy = RetrievalMode(mode)
        limit = max(1, min(int(k), MAX_K))
        requested = filters or RetrievalFilters()
        max_clearance = AccessPolicy.max_clearance(role)
        allowed = AccessPolicy.narrow(role, requested.classifications)
        if requested.classifications is not None and not allowed:
            self._audit.append(
                ACTOR,
                "access.denied",
                None,
                {
                    "reason": "filter_above_clearance",
                    "role": role.value,
                    "requested": sorted(item.value for item in requested.classifications),
                },
            )
            return RetrievalResult(
                query=query,
                role=role,
                mode=strategy,
                latency_ms=(time.perf_counter() - started) * 1000.0,
            )

        fetch_k = max(self._settings.fetch_k, 4 * limit)
        if requested.doc_ids or requested.source_types:
            fetch_k *= 3

        retrieval_query = self._expand_query(query)
        bm25_hits: list[Hit] = []
        vector_hits: list[Hit] = []
        if strategy in {RetrievalMode.BM25, RetrievalMode.HYBRID}:
            tokens = analyze(retrieval_query, stem=self._settings.stem_analyzer)
            bm25_hits = self._lexical.search(tokens, fetch_k, max_clearance)
        if strategy in {RetrievalMode.VECTOR, RetrievalMode.HYBRID}:
            self.ensure_embeddings()
            query_vector = self._embeddings.embed_query(retrieval_query)
            vector_hits = self._vector.search(
                self._embeddings.profile, query_vector, fetch_k, max_clearance
            )

        candidate_rowids = list(dict.fromkeys(hit.chunk_rowid for hit in bm25_hits + vector_hits))
        records = self._store.chunks_by_rowids(candidate_rowids)
        by_rowid = {record.chunk_rowid: record for record in records}
        by_id = {record.chunk_id: record for record in records}

        requested_classes = allowed if requested.classifications is not None else None
        bm25_ids, bm25_meta = self._translate(bm25_hits, by_rowid, requested_classes, requested)
        vector_ids, vector_meta = self._translate(
            vector_hits, by_rowid, requested_classes, requested
        )
        fused = (
            rrf([bm25_ids, vector_ids], k=self._settings.rrf_k) if (bm25_ids or vector_ids) else []
        )
        fused_scores = dict(fused)
        candidate_count = len(fused)
        if strategy is RetrievalMode.HYBRID:
            fused = self._prefer_canonical_sections(fused, by_id)

        use_rerank = rerank if rerank is not None else self._settings.rerank_provider != "none"
        rerank_scores: dict[str, float] = {}
        if use_rerank:
            fused, rerank_scores = self._apply_rerank(query, fused, by_id)

        items: list[RetrievedChunk] = []
        for rank, (chunk_id, rrf_score) in enumerate(fused[:limit], start=1):
            record = by_id.get(chunk_id)
            if record is None:  # pragma: no cover - fused ids come from records
                continue
            bm25_rank, bm25_score = bm25_meta.get(chunk_id, (None, None))
            vector_rank, vector_similarity = vector_meta.get(chunk_id, (None, None))
            scores = ScoreBreakdown(
                bm25_rank=bm25_rank,
                bm25_score=bm25_score,
                vector_rank=vector_rank,
                vector_distance=None if vector_similarity is None else 1.0 - vector_similarity,
                rrf=fused_scores.get(chunk_id, rrf_score),
                rerank=rerank_scores.get(chunk_id) if use_rerank else None,
            )
            items.append(
                record.to_retrieved().model_copy(
                    update={"scores": scores, "rank": rank, "source_query": query}
                )
            )

        try:
            AccessPolicy.enforce(items, role)
        except AccessViolation:
            self._audit.append(
                ACTOR,
                "access.denied",
                None,
                {
                    "reason": "post_fusion",
                    "role": role.value,
                    "query_hash": _query_hash(query),
                    "offending": [
                        chunk.chunk_id
                        for chunk in items
                        if not AccessPolicy.can_read(role, chunk.classification)
                    ][:10],
                },
            )
            raise

        return RetrievalResult(
            query=query,
            role=role,
            mode=strategy,
            items=items,
            candidate_count=candidate_count,
            latency_ms=(time.perf_counter() - started) * 1000.0,
        )

    def ensure_embeddings(self) -> int:
        """Embed missing chunks for the active profile; return how many were added."""
        profile = self._embeddings.profile
        self._vector.ensure(profile)
        missing = self._store.missing_embeddings(profile)
        embedded = 0
        for start in range(0, len(missing), EMBED_BATCH_SIZE):
            batch = missing[start : start + EMBED_BATCH_SIZE]
            vectors = self._embeddings.embed_documents([chunk.index_text for chunk in batch])
            if len(vectors) != len(batch):
                raise EmbeddingUnavailable(
                    f"embedding adapter returned {len(vectors)} vectors for {len(batch)} chunks"
                )
            self._store.save_embeddings(
                profile,
                [
                    EmbeddingWrite(
                        chunk_rowid=chunk.chunk_rowid,
                        vector=tuple(vector),
                        clearance=chunk.clearance,
                    )
                    for chunk, vector in zip(batch, vectors, strict=True)
                ],
            )
            embedded += len(batch)
        return embedded

    def document_frequency(self, token: str) -> int:
        """Return the number of chunks containing an analyzed token."""
        return self._lexical.document_frequency(token)

    def doc_count(self) -> int:
        """Return the number of indexed chunks."""
        return self._lexical.count()

    def internal_fingerprints(self) -> LeakDetector:
        """Return the leak detector, rebuilt only when the index revision changes."""
        revision = self._store.index_revision()
        if self._leak_detector is None or self._leak_revision != revision:
            self._leak_detector = LeakDetector.from_chunks(
                self._store.internal_chunks(), self._store.public_chunks()
            )
            self._leak_revision = revision
        return self._leak_detector

    # ------------------------------------------------------------------- helpers
    @staticmethod
    def _expand_query(query: str) -> str:
        """Bridge colloquial price questions to the canonical ``precio`` token.

        The fake embedder is lexical by construction, so "cuánto cuesta" cannot
        match a document titled "Servicios y precios". A real embedder handles
        this semantically; the deterministic synonym keeps the fake profile (and
        therefore CI) aligned with the product intent. The query text returned
        to callers and traces is always the original one.
        """
        folded = fold(query)
        if any(intent in folded for intent in PRICE_INTENTS) and "precio" not in folded:
            return f"{query} precio"
        return query

    def _matches(
        self,
        record: ChunkRecord,
        allowed: frozenset[Classification] | None,
        filters: RetrievalFilters,
    ) -> bool:
        if allowed is not None and record.classification not in allowed:
            return False
        if filters.doc_ids and record.document_id not in filters.doc_ids:
            return False
        return not (filters.source_types and record.source_type not in filters.source_types)

    def _translate(
        self,
        hits: Sequence[Hit],
        by_rowid: dict[int, ChunkRecord],
        allowed: frozenset[Classification] | None,
        filters: RetrievalFilters,
    ) -> tuple[list[str], dict[str, tuple[int, float]]]:
        ids: list[str] = []
        meta: dict[str, tuple[int, float]] = {}
        for hit in hits:
            record = by_rowid.get(hit.chunk_rowid)
            if record is None or not self._matches(record, allowed, filters):
                continue
            rank = len(ids) + 1
            ids.append(record.chunk_id)
            meta[record.chunk_id] = (rank, hit.score)
        return ids, meta

    @staticmethod
    def _prefer_canonical_sections(
        fused: list[tuple[str, float]],
        by_id: dict[str, ChunkRecord],
    ) -> list[tuple[str, float]]:
        """Demote chunks whose match comes from a FAQ question heading.

        Question headings are navigation labels, not topical evidence. A merged
        FAQ chunk that repeats every query term describes *where* to look, not
        *what* the canonical document says, so it receives a small deterministic
        prior (10%). The RRF score reported to callers stays unmodified; only
        the ordering used to cut ``k`` changes.
        """

        def ordering(item: tuple[str, float]) -> tuple[float, float, str]:
            chunk_id, score = item
            record = by_id.get(chunk_id)
            question_heading = bool(
                record and any(heading.strip().endswith("?") for heading in record.heading_path)
            )
            effective = score * 0.9 if question_heading else score
            return (-effective, -score, chunk_id)

        return sorted(fused, key=ordering)

    def _apply_rerank(
        self,
        query: str,
        fused: list[tuple[str, float]],
        by_id: dict[str, ChunkRecord],
    ) -> tuple[list[tuple[str, float]], dict[str, float]]:
        if self._reranker is None:
            raise ConfigError(
                "Rerank was requested but no reranker is configured. Set "
                "CLINIC_RERANK_PROVIDER=fake|onnx or run with --fake."
            )
        head = fused[: self._settings.rerank_top_n]
        tail = fused[self._settings.rerank_top_n :]
        passages = [by_id[chunk_id].index_text for chunk_id, _ in head if chunk_id in by_id]
        scores = self._reranker.rerank(query, passages)
        if len(scores) != len(passages):
            raise ConfigError(
                f"reranker {self._reranker.name} returned {len(scores)} scores for "
                f"{len(passages)} passages"
            )
        scored: dict[str, float] = {}
        position = 0
        for chunk_id, _ in head:
            if chunk_id in by_id:
                scored[chunk_id] = float(scores[position])
                position += 1
        reordered = sorted(
            head,
            key=lambda item: (
                -scored.get(item[0], 0.0),
                -item[1],
                item[0],
            ),
        )
        return reordered + tail, scored


__all__ = ["RetrievalResult", "RetrievalService"]
