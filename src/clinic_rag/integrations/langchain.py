"""LangChain retriever adapter over the public SDK facade (S4).

The retriever is role-bound at construction: a patient retriever can never
return internal documents because the role travels to the retrieval service and
into the SQL clearance filter, not to the query.
"""

from __future__ import annotations

from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict, Field

from clinic_rag.application.facade import ClinicRag
from clinic_rag.domain.models import RetrievalMode, Role


class ClinicRetriever(BaseRetriever):
    """LangChain retriever that returns Ceibo knowledge chunks as ``Document``s."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    rag: ClinicRag = Field(exclude=True)
    role: Role = Role.PATIENT
    k: int = 5
    mode: RetrievalMode = RetrievalMode.HYBRID
    rerank: bool | None = None

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun | None = None,
    ) -> list[Document]:
        del run_manager
        chunks = self.rag.search(
            query,
            role=self.role,
            k=self.k,
            mode=self.mode,
            rerank=self.rerank,
        )
        return [
            Document(
                page_content=chunk.text,
                metadata={
                    "chunk_id": chunk.chunk_id,
                    "doc_id": chunk.doc_id,
                    "title": chunk.doc_title,
                    "heading_path": list(chunk.heading_path),
                    "classification": chunk.classification.value,
                    "score": chunk.scores.rrf,
                },
            )
            for chunk in chunks
        ]


def build_patient_retriever(rag: ClinicRag, **kwargs: Any) -> ClinicRetriever:
    """Return a retriever permanently bound to the patient clearance."""
    return ClinicRetriever(rag=rag, role=Role.PATIENT, **kwargs)


__all__ = ["ClinicRetriever", "build_patient_retriever"]
