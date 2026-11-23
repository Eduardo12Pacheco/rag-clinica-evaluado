"""Document store: versions, atomic replacement, embeddings, conversations (S7, S19)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError, OperationalError

from clinic_rag.adapters.storage.clock import SystemClock
from clinic_rag.adapters.storage.engine import make_engine
from clinic_rag.adapters.storage.lexical_index import Fts5Index
from clinic_rag.adapters.storage.repositories import SqlConversationStore, SqlDocumentStore
from clinic_rag.adapters.storage.vector_index import make_vector_index
from clinic_rag.application.ports import (
    ChunkInsert,
    ConversationTurn,
    DocumentFilters,
    EmbeddingInsert,
    EmbeddingProfile,
    EmbeddingWrite,
    IngestPlan,
)
from clinic_rag.domain.ids import chunk_id
from clinic_rag.domain.models import Classification, Role

PROFILE = EmbeddingProfile(provider="fake", model="repo", dim=3)
TS = "2026-11-23T12:00:00.000Z"


def _vector(index: int) -> tuple[float, ...]:
    vectors = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (1.0, 1.0, 0.0)]
    return vectors[index % len(vectors)]


def _plan(  # noqa: PLR0913 - test builder mirrors the plan fields
    *,
    version: int,
    texts: Sequence[str],
    classification: Classification = Classification.PUBLIC,
    embeddings: bool = True,
    doc_id: str = "demo-doc",
    action: str = "added",
) -> IngestPlan:
    chunks = [
        ChunkInsert(
            chunk_id=chunk_id(doc_id, version, ordinal, text),
            ordinal=ordinal,
            text=text,
            index_text=f"Demo > {text}",
            start=ordinal * 10,
            end=ordinal * 10 + len(text),
            heading_path=("Demo",),
            classification=classification,
            token_estimate=len(text.split()),
            risk_flags=[],
            chunker="markdown_600",
            content_hash=f"chunk-{version}-{ordinal}",
        )
        for ordinal, text in enumerate(texts)
    ]
    profile_embeddings = (
        [
            EmbeddingInsert(chunk_id=chunk.chunk_id, profile=PROFILE, vector=_vector(index))
            for index, chunk in enumerate(chunks)
        ]
        if embeddings
        else []
    )
    return IngestPlan(
        document_id=doc_id,
        title="Demo document",
        classification=classification,
        source_type="markdown",
        content_hash=f"hash-{version}",
        action=action,  # type: ignore[arg-type]
        version=version,
        canonical_text="\n".join(texts),
        created_at=TS,
        status="active",
        chunks=chunks,
        embeddings=profile_embeddings,
    )


@pytest.fixture
def store(storage_engine: Engine) -> SqlDocumentStore:
    return SqlDocumentStore(
        storage_engine,
        lexical=Fts5Index(storage_engine),
        vector=make_vector_index(storage_engine),
        clock=SystemClock(),
    )


def test_save_ingest_persists_document_version_and_chunks(
    store: SqlDocumentStore, storage_engine: Engine
) -> None:
    outcome = store.save_ingest(_plan(version=1, texts=["limpieza dental", "horario sábado"]))

    assert outcome.doc_id == "demo-doc"
    assert outcome.action == "added"
    assert outcome.version == 1
    assert outcome.n_chunks == 2
    document = store.get_document("demo-doc")
    assert document is not None
    assert document.status == "active"
    assert document.current_version == 1
    assert document.classification is Classification.PUBLIC
    version = store.current_version("demo-doc")
    assert version is not None
    assert version.canonical_text == "limpieza dental\nhorario sábado"
    assert [chunk.ordinal for chunk in store.list_chunks("demo-doc")] == [0, 1]
    summaries = store.list_documents()
    assert len(summaries) == 1
    assert summaries[0].n_chunks == 2
    assert Fts5Index(storage_engine).count() == 2


def test_save_ingest_replaces_old_chunks_in_every_index(
    store: SqlDocumentStore, storage_engine: Engine
) -> None:
    store.save_ingest(_plan(version=1, texts=["texto antiguo"]))
    old_ids = [chunk.chunk_id for chunk in store.list_chunks("demo-doc")]

    outcome = store.save_ingest(
        _plan(version=2, texts=["texto nuevo", "otra cosa"], action="updated")
    )

    assert outcome.action == "updated"
    assert outcome.n_chunks == 2
    assert store.get_document("demo-doc").current_version == 2  # type: ignore[union-attr]
    versions = store.list_versions("demo-doc")
    assert [version.version for version in versions] == [2, 1]
    assert versions[0].is_current is True
    assert versions[1].is_current is False
    assert all(chunk.version == 2 for chunk in store.list_chunks("demo-doc"))
    with storage_engine.connect() as conn:
        for rowid in old_ids:
            assert (
                conn.exec_driver_sql(
                    "SELECT count(*) FROM chunk_embeddings WHERE chunk_rowid = ?", (rowid,)
                ).scalar_one()
                == 0
            )
    assert Fts5Index(storage_engine).count() == 2


def test_embeddings_can_be_written_later(store: SqlDocumentStore, storage_engine: Engine) -> None:
    store.save_ingest(_plan(version=1, texts=["limpieza dental"], embeddings=False))
    chunks = store.list_chunks("demo-doc")
    assert [chunk.chunk_id for chunk in store.missing_embeddings(PROFILE)] == [chunks[0].chunk_id]

    written = store.save_embeddings(
        PROFILE,
        [EmbeddingWrite(chunk_rowid=chunks[0].chunk_rowid, vector=(1.0, 0.0, 0.0), clearance=0)],
    )

    assert written == 1
    assert store.missing_embeddings(PROFILE) == []
    hits = make_vector_index(storage_engine).search(PROFILE, (1.0, 0.0, 0.0), 3, 0)
    assert [hit.chunk_rowid for hit in hits] == [chunks[0].chunk_rowid]


def test_delete_document_keeps_versions_and_reactivation_increments(
    store: SqlDocumentStore, storage_engine: Engine
) -> None:
    store.save_ingest(_plan(version=1, texts=["limpieza dental"]))
    assert store.delete_document("demo-doc") is True

    document = store.get_document("demo-doc")
    assert document is not None
    assert document.status == "deleted"
    assert store.list_chunks("demo-doc") == []
    assert [version.version for version in store.list_versions("demo-doc")] == [1]
    assert Fts5Index(storage_engine).count() == 0
    assert store.delete_document("missing") is False

    outcome = store.save_ingest(_plan(version=2, texts=["reactivado"], action="updated"))

    assert outcome.version == 2
    assert store.get_document("demo-doc").status == "active"  # type: ignore[union-attr]
    assert store.list_chunks("demo-doc")[0].text == "reactivado"


def test_save_ingest_rolls_back_atomically(
    store: SqlDocumentStore,
    storage_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store.save_ingest(_plan(version=1, texts=["viejo uno", "viejo dos"], embeddings=False))
    original = store._insert_chunk
    calls = {"count": 0}

    def failing(conn: object, plan: IngestPlan, chunk: ChunkInsert) -> int:
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("boom after delete")
        return original(conn, plan, chunk)  # type: ignore[arg-type]

    monkeypatch.setattr(store, "_insert_chunk", failing)
    with pytest.raises(RuntimeError, match="boom"):
        store.save_ingest(_plan(version=2, texts=["nuevo uno", "nuevo dos"], action="updated"))

    assert store.get_document("demo-doc").current_version == 1  # type: ignore[union-attr]
    assert [chunk.text for chunk in store.list_chunks("demo-doc")] == ["viejo uno", "viejo dos"]
    assert len(store.list_versions("demo-doc")) == 1
    assert Fts5Index(storage_engine).count() == 2


def test_chunk_accessors_and_classification_filters(
    store: SqlDocumentStore, storage_engine: Engine
) -> None:
    store.save_ingest(_plan(version=1, texts=["público"], classification=Classification.PUBLIC))
    store.save_ingest(
        _plan(
            version=1,
            texts=["interno"],
            classification=Classification.INTERNAL,
            doc_id="internal-doc",
        )
    )

    assert [chunk.text for chunk in store.internal_chunks()] == ["interno"]
    assert [chunk.text for chunk in store.public_chunks()] == ["público"]
    assert len(store.all_chunk_texts()) == 2
    chunk = store.get_chunk(store.list_chunks("demo-doc")[0].chunk_id)
    assert chunk is not None
    assert chunk.doc_title == "Demo document"
    assert store.get_chunk("missing") is None
    assert [item.chunk_id for item in store.chunks_by_rowids([chunk.chunk_rowid, 999])] == [
        chunk.chunk_id
    ]

    patient = store.list_documents(DocumentFilters(role=Role.PATIENT))
    operator = store.list_documents(DocumentFilters(role=Role.OPERATOR))
    assert {item.id for item in patient} == {"demo-doc"}
    assert {item.id for item in operator} == {"demo-doc", "internal-doc"}
    assert store.count_documents(DocumentFilters(role=Role.PATIENT)) == 1
    assert store.count_documents() == 2


def test_list_documents_filters_and_pagination(store: SqlDocumentStore) -> None:
    for index in range(3):
        store.save_ingest(
            _plan(
                version=1,
                texts=[f"texto {index}"],
                doc_id=f"doc-{index}",
                embeddings=False,
            )
        )

    assert len(store.list_documents(DocumentFilters(limit=2))) == 2
    assert len(store.list_documents(DocumentFilters(offset=2))) == 1
    assert [item.id for item in store.list_documents(DocumentFilters(query="doc-1"))] == ["doc-1"]
    store.delete_document("doc-2")
    assert [item.id for item in store.list_documents(DocumentFilters(status="deleted"))] == [
        "doc-2"
    ]


def test_get_version_and_missing_document(store: SqlDocumentStore) -> None:
    store.save_ingest(_plan(version=1, texts=["uno"]))

    assert store.get_version("demo-doc", 1) is not None
    assert store.get_version("demo-doc", 9) is None
    assert store.get_document("nope") is None
    assert len(store.public_chunks()) == 1


def test_conversation_store_creates_and_returns_last_turns(storage_engine: Engine) -> None:
    store = SqlConversationStore(storage_engine, clock=SystemClock())
    for index in range(5):
        store.append_turn(
            "conv-1",
            ConversationTurn(
                idx=index,
                question_redacted=f"pregunta {index}",
                answer_redacted=f"respuesta {index}",
                status="answered",
                trace_id=f"trace-{index}",
                created_at=TS,
            ),
            role=Role.PATIENT,
            channel="sdk",
        )

    history = store.history("conv-1", n=3)

    assert [turn.idx for turn in history] == [2, 3, 4]
    assert history[-1].answer_redacted == "respuesta 4"
    assert store.history("missing") == []
    with storage_engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT count(*) FROM conversations").scalar_one() == 1
        assert conn.exec_driver_sql("SELECT count(*) FROM conversation_turns").scalar_one() == 5


def test_conversation_rejects_duplicate_turn_index(storage_engine: Engine) -> None:
    store = SqlConversationStore(storage_engine, clock=SystemClock())
    turn = ConversationTurn(idx=0, question_redacted="q", answer_redacted="a", status="answered")
    store.append_turn("conv", turn)

    with pytest.raises(IntegrityError):
        store.append_turn("conv", turn)


def test_document_store_requires_migrated_database(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "empty.db")
    store = SqlDocumentStore(engine, lexical=Fts5Index(engine), vector=make_vector_index(engine))
    with pytest.raises(OperationalError):
        store.list_documents()
    engine.dispose()
