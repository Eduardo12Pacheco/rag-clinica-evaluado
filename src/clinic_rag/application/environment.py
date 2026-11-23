"""Portable environment description attached to measured reports (D30, S42).

Every real-model result carries enough context to be reproducible without
leaking absolute home paths: operating system, CPU, GPU, Python, Ollama version
and the digests of the models that produced the numbers.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from clinic_rag.domain.models import DomainModel


class EnvironmentInfo(DomainModel):
    """Where and with which models a measurement was produced."""

    profile: Literal["fake", "real"]
    os: str
    platform: str
    python: str
    cpu: str
    gpu: str | None = None
    created_at: str
    ollama_url: str | None = None
    ollama_version: str | None = None
    embeddings: str | None = None
    reranker: str | None = None
    judge: str | None = None
    model_digests: dict[str, str] = Field(default_factory=dict)


__all__ = ["EnvironmentInfo"]
