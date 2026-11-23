"""Explicit error hierarchy for the RAG service.

Every raised error is a ``ClinicRagError`` so callers (CLI, API, MCP) can map it
to an exit code or HTTP status without inspecting free-form exception strings.
"""

from __future__ import annotations


class ClinicRagError(Exception):
    """Base class for every error raised by the package."""


class AccessViolation(ClinicRagError):
    """A chunk above the caller's clearance reached the output boundary."""


class ClinicalDataRejected(ClinicRagError):
    """An ingestion source declared ``classification: clinical`` (P3 is out of scope)."""


class FrontMatterError(ClinicRagError):
    """Markdown front matter is missing or invalid."""


class ParseError(ClinicRagError):
    """A parser could not extract canonical text from a source file."""


class FileTooLarge(ClinicRagError):
    """A source file exceeds the configured ingestion limits."""


class EmbeddingUnavailable(ClinicRagError):
    """The embedding model is unreachable or returned an invalid response."""


class ModelUnavailable(ClinicRagError):
    """The chat model is unreachable or returned an invalid response."""


class LlmProtocolError(ClinicRagError):
    """The model did not produce valid JSON matching the requested schema."""


class QuestionTooLong(ClinicRagError):
    """A question exceeds the 1,000 character limit."""


class ConfigError(ClinicRagError):
    """Settings or adapter configuration is invalid."""


class NotSeeded(ClinicRagError):
    """The data directory has no ingested knowledge base yet."""


class VectorExtensionUnavailable(ClinicRagError):
    """The sqlite-vec extension is required but cannot be loaded."""


class ChecksumMismatch(ClinicRagError):
    """A downloaded model file does not match its pinned SHA-256."""


class DatasetError(ClinicRagError):
    """The golden dataset or an experiment spec is invalid."""


class GateFailure(ClinicRagError):
    """A regression gate (evaluation or experiment) failed."""
