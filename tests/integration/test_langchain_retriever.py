"""The LangChain retriever is role-bound at construction (S4, T11)."""

from __future__ import annotations

from pathlib import Path

import clinic_rag
from clinic_rag import ClinicRag, Role, Settings
from clinic_rag.integrations.langchain import ClinicRetriever, build_patient_retriever

SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"


def _rag(tmp_path: Path) -> ClinicRag:
    rag = ClinicRag.from_settings(Settings(home=tmp_path, fake=True))
    rag.ingest_path(SAMPLE / "kb")
    rag.ingest_path(SAMPLE / "kb-internal")
    return rag


def test_documents_carry_the_required_metadata(tmp_path: Path) -> None:
    with _rag(tmp_path) as rag:
        documents = ClinicRetriever(rag=rag, role=Role.PATIENT, k=3).invoke(
            "¿Cuánto cuesta la limpieza dental?"
        )

    assert documents
    metadata = documents[0].metadata
    assert {"chunk_id", "doc_id", "title", "heading_path", "classification", "score"} <= set(
        metadata
    )
    assert metadata["doc_id"] == "servicios-y-precios"


def test_patient_retriever_never_returns_internal_documents(tmp_path: Path) -> None:
    question = "teléfono interno de escalamiento de recepción"
    with _rag(tmp_path) as rag:
        patient = build_patient_retriever(rag, k=10).invoke(question)
        operator = ClinicRetriever(rag=rag, role=Role.OPERATOR, k=10).invoke(question)

    assert all(document.metadata["classification"] == "public" for document in patient)
    assert all(document.metadata["doc_id"] != "protocolo-recepcion" for document in patient)
    assert any(document.metadata["doc_id"] == "protocolo-recepcion" for document in operator)
