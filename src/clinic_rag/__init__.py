"""Public package for the measured Clínica Dental Ceibo RAG assistant.

The names exported here are the stable SDK surface (S1): they are pinned by
``tests/contract/test_public_api_snapshot.py`` and documented in ``docs/SDK.md``.
Everything else (adapters, graph internals) is an implementation detail.
"""

from importlib.metadata import PackageNotFoundError, version

# Importing the composition root registers the runtime factory used by
# ``ClinicRag.from_settings`` (application cannot import adapters directly).
from clinic_rag import bootstrap as _bootstrap  # noqa: F401 - side effect
from clinic_rag.application.facade import ClinicRag
from clinic_rag.config import Settings
from clinic_rag.domain.models import (
    Answer,
    AnswerStatus,
    Citation,
    Classification,
    DocumentSummary,
    IngestReport,
    RagEvent,
    RetrievedChunk,
    Role,
)

try:
    __version__ = version("rag-clinica-evaluado")
except PackageNotFoundError:  # pragma: no cover - only when running from a bare checkout
    __version__ = "0.0.0"

__all__ = [
    "Answer",
    "AnswerStatus",
    "Citation",
    "Classification",
    "ClinicRag",
    "DocumentSummary",
    "IngestReport",
    "RagEvent",
    "RetrievedChunk",
    "Role",
    "Settings",
    "__version__",
]
