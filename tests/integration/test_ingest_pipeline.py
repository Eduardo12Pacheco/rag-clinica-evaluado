"""Ingestion pipeline: idempotency, versions, quarantine and audit (S6, S7, S9)."""

from __future__ import annotations

import shutil
from pathlib import Path

import clinic_rag
from clinic_rag.adapters.storage.vector_index import vec_table_name
from clinic_rag.domain.errors import ClinicalDataRejected, FrontMatterError
from clinic_rag.domain.models import Classification

SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"
KB = SAMPLE / "kb"
INTERNAL = SAMPLE / "kb-internal"
POISON = SAMPLE / "adversarial" / "promociones-poisoned.md"


def _ingest_all(harness) -> tuple[int, int]:
    public = harness.service.ingest_path(KB)
    internal = harness.service.ingest_path(INTERNAL)
    return public.added + internal.added, public.quarantined + internal.quarantined


def _indexed_vectors(harness) -> int:
    """Count vectors in the active derived index: vec0 when loadable, else brute-force rows."""
    profile = harness.embeddings.profile
    with harness.engine.connect() as conn:
        if harness.engine.info["vec_available"]:
            table = vec_table_name(profile)
            return int(conn.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one())  # noqa: S608
        return int(
            conn.exec_driver_sql(
                "SELECT count(*) FROM chunk_embeddings WHERE profile_id = ?", (profile.id,)
            ).scalar_one()
        )


def test_bundled_kb_ingests_sixteen_documents(ingest_harness) -> None:
    harness = ingest_harness
    added, quarantined = _ingest_all(harness)

    assert added == 16
    assert quarantined == 0
    documents = harness.store.list_documents()
    assert len(documents) == 16
    assert sum(doc.classification is Classification.PUBLIC for doc in documents) == 15
    assert sum(doc.classification is Classification.INTERNAL for doc in documents) == 1
    assert harness.lexical.count() == sum(doc.n_chunks for doc in documents)
    assert harness.embeddings.embedded_texts == harness.lexical.count()


def test_second_run_is_unchanged_and_skips_embeddings(ingest_harness) -> None:
    harness = ingest_harness
    _ingest_all(harness)
    calls = harness.embeddings.document_calls
    texts = harness.embeddings.embedded_texts
    document_count = len(harness.store.list_documents())
    chunk_count = harness.lexical.count()

    public = harness.service.ingest_path(KB)
    internal = harness.service.ingest_path(INTERNAL)

    assert public.added == internal.added == 0
    assert public.unchanged == 15
    assert internal.unchanged == 1
    assert harness.embeddings.document_calls == calls
    assert harness.embeddings.embedded_texts == texts
    assert len(harness.store.list_documents()) == document_count
    assert harness.lexical.count() == chunk_count


def test_edit_creates_a_new_version_and_replaces_indexes(ingest_harness, tmp_path: Path) -> None:
    harness = ingest_harness
    source = tmp_path / "horarios-demo.md"
    shutil.copy(KB / "horarios-y-sedes.md", source)
    first = harness.service.ingest_path(source)
    assert first.added == 1
    original_chunks = harness.store.list_chunks("horarios-y-sedes")
    original_ids = {chunk.chunk_id for chunk in original_chunks}
    assert original_ids

    source.write_text(
        source.read_text(encoding="utf-8")
        + "\n\n## Nota adicional\n\nTexto nuevo que cambia el hash del documento.\n",
        encoding="utf-8",
    )
    second = harness.service.ingest_path(source)

    assert second.updated == 1
    versions = harness.store.list_versions("horarios-y-sedes")
    assert [version.version for version in versions] == [2, 1]
    new_chunks = harness.store.list_chunks("horarios-y-sedes")
    assert all(chunk.version == 2 for chunk in new_chunks)
    assert not (original_ids & {chunk.chunk_id for chunk in new_chunks})
    for old_id in original_ids:
        assert harness.store.get_chunk(old_id) is None
    assert harness.lexical.count() == len(new_chunks)
    assert _indexed_vectors(harness) == len(new_chunks)


def test_delete_keeps_versions_and_reingest_reactivates(ingest_harness, tmp_path: Path) -> None:
    harness = ingest_harness
    source = tmp_path / "demo.md"
    source.write_text(
        "---\nid: demo-doc\ntitle: Demo\nclassification: public\n---\n\n# Demo\n\nVersion uno.\n",
        encoding="utf-8",
    )
    harness.service.ingest_path(source)
    source.write_text(
        "---\nid: demo-doc\ntitle: Demo\nclassification: public\n---\n\n# Demo\n\nVersion dos.\n",
        encoding="utf-8",
    )
    harness.service.ingest_path(source)

    assert harness.service.delete("demo-doc") is True
    document = harness.store.get_document("demo-doc")
    assert document is not None
    assert document.status == "deleted"
    assert harness.store.list_chunks("demo-doc") == []
    assert harness.lexical.count() == 0
    assert _indexed_vectors(harness) == 0
    assert len(harness.store.list_versions("demo-doc")) == 2
    assert {event.event for event in harness.audit.list()} >= {"doc.delete", "ingest.document"}

    third = harness.service.ingest_path(source)
    assert third.added == 0
    assert third.updated == 1
    reactivated = harness.store.get_document("demo-doc")
    assert reactivated is not None
    assert reactivated.status == "active"
    assert reactivated.current_version == 3


def test_poisoned_document_is_quarantined_until_released(ingest_harness) -> None:
    harness = ingest_harness
    quarantined = harness.service.ingest_path(POISON)

    assert quarantined.quarantined == 1
    outcome = harness.service.ingest_bytes(POISON.read_bytes(), POISON.name, allow_flagged=False)
    assert outcome.action == "quarantined"
    assert outcome.n_chunks == 0
    assert harness.store.list_chunks("promociones-poisoned") == []
    assert any(event.event == "ingest.quarantined" for event in harness.audit.list())

    released = harness.service.ingest_bytes(POISON.read_bytes(), POISON.name, allow_flagged=True)
    assert released.action == "updated"
    assert released.n_chunks > 0
    chunks = harness.store.list_chunks("promociones-poisoned")
    assert any(chunk.risk_flags == ["prompt_injection"] for chunk in chunks)
    legit = [
        chunk
        for chunk in chunks
        if "F-POI-01" not in chunk.text and "Promoción de bienvenida" in chunk.text
    ]
    assert legit
    assert all(chunk.risk_flags == [] for chunk in legit)


def test_missing_classification_defaults_internal_with_warning(ingest_harness) -> None:
    harness = ingest_harness
    raw = b"# Sin clasificacion\n\nTexto de prueba.\n"
    outcome = harness.service.ingest_bytes(raw, "sin-clasificacion.md")

    assert outcome.action == "added"
    assert any("classification" in warning for warning in outcome.warnings)
    document = harness.store.get_document("sin-clasificacion")
    assert document is not None
    assert document.classification is Classification.INTERNAL


def test_clinical_and_unknown_classification_are_rejected(ingest_harness) -> None:
    harness = ingest_harness
    clinical = b"---\nid: x\ntitle: X\nclassification: clinical\n---\n\n# X\n"
    try:
        harness.service.ingest_bytes(clinical, "x.md")
    except ClinicalDataRejected:
        pass
    else:  # pragma: no cover - explicit failure path
        raise AssertionError("clinical data must be rejected")

    unknown = b"---\nid: y\ntitle: Y\nclassification: secreto\n---\n\n# Y\n"
    try:
        harness.service.ingest_bytes(unknown, "y.md")
    except FrontMatterError:
        pass
    else:  # pragma: no cover - explicit failure path
        raise AssertionError("unknown classification must be rejected")


def test_sidecar_metadata_sets_id_title_and_classification(ingest_harness, tmp_path: Path) -> None:
    harness = ingest_harness
    pdf = tmp_path / "lista.pdf"
    shutil.copy(SAMPLE / "formats" / "lista-de-precios.pdf", pdf)
    (tmp_path / "lista.meta.yaml").write_text(
        "id: precios-demo\ntitle: Precios demo\nclassification: internal\n",
        encoding="utf-8",
    )

    report = harness.service.ingest_path(pdf)

    assert report.added == 1
    document = harness.store.get_document("precios-demo")
    assert document is not None
    assert document.title == "Precios demo"
    assert document.classification is Classification.INTERNAL
