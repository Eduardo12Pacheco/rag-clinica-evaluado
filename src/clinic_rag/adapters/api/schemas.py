"""Pydantic request/response schemas for the REST API (S44, D24, T15).

Responses reuse the frozen domain models; only request bodies and the small
pagination/envelope helpers live here. Extra fields are rejected so a client
typo never changes server behaviour silently.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from clinic_rag.domain.models import RetrievalFilters, RetrievalMode, RunOptions


class ApiModel(BaseModel):
    """Base request model that rejects unknown fields."""

    model_config = ConfigDict(extra="forbid")


class LoginRequest(ApiModel):
    """Operator login body."""

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class QueryRequest(ApiModel):
    """One agentic question; ``role`` is only honoured for browser sessions."""

    question: str = Field(min_length=1, max_length=1000)
    role: Literal["patient", "operator"] | None = None
    conversation_id: str | None = Field(default=None, max_length=128)
    options: dict[str, Any] | None = None

    @field_validator("question")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question must not be blank")
        return value


class SearchRequest(ApiModel):
    """Retrieval-only request with score breakdown."""

    query: str = Field(min_length=1, max_length=1000)
    role: Literal["patient", "operator"] | None = None
    k: int = Field(default=5, ge=1, le=20)
    mode: Literal["bm25", "vector", "hybrid"] = "hybrid"
    rerank: bool | None = None
    filters: dict[str, Any] | None = None


class EvalRunRequest(ApiModel):
    """Start a quick or full evaluation job."""

    kind: Literal["quick", "full"] = "quick"
    fake: bool = True
    judge: Literal["deterministic", "llm"] = "deterministic"
    categories: list[str] = Field(default_factory=list)


class ExperimentRunRequest(ApiModel):
    """Start an experiment grid from a bundled preset or inline YAML."""

    preset: str | None = "quick"
    spec_yaml: str | None = None
    fake: bool = True


class ApiKeyCreateRequest(ApiModel):
    """Create a role-bound API key."""

    name: str = Field(min_length=1, max_length=80)
    role: Literal["patient", "operator"]


class OpenAiKeyRequest(ApiModel):
    """Write-only OpenAI key body."""

    api_key: str = Field(min_length=8, max_length=512)


class SettingsUpdateRequest(ApiModel):
    """Partial settings update (admin only)."""

    values: dict[str, Any] = Field(default_factory=dict)


class TestConnectionRequest(ApiModel):
    """Test one model provider without storing anything."""

    target: Literal["chat", "embeddings"] = "chat"


def build_options(raw: dict[str, Any] | None) -> RunOptions:
    """Validate the optional per-run options of a query request."""
    if not raw:
        return RunOptions()
    return RunOptions.model_validate(raw)


def build_filters(raw: dict[str, Any] | None) -> RetrievalFilters | None:
    """Validate optional metadata filters; they can only narrow clearance."""
    if not raw:
        return None
    return RetrievalFilters.model_validate(raw)


def options_from_request(request: QueryRequest | SearchRequest) -> dict[str, Any]:
    """Extract run options shared by the query and search endpoints."""
    if isinstance(request, QueryRequest):
        return request.options or {}
    return {}


def mode_or_default(value: str | RetrievalMode) -> RetrievalMode:
    """Coerce a request mode into the domain enum."""
    return value if isinstance(value, RetrievalMode) else RetrievalMode(value)


__all__ = [
    "ApiKeyCreateRequest",
    "ApiModel",
    "EvalRunRequest",
    "ExperimentRunRequest",
    "LoginRequest",
    "OpenAiKeyRequest",
    "QueryRequest",
    "SearchRequest",
    "SettingsUpdateRequest",
    "TestConnectionRequest",
    "build_filters",
    "build_options",
    "mode_or_default",
    "options_from_request",
]
