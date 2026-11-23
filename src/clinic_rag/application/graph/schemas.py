"""Validated JSON output schemas for every structured LLM task (D12).

Every chat adapter binds the schema of the task it is running, so an invalid
model answer is caught before a node consumes it. The repair retry in the
adapters feeds the validation error back to the model without ever trusting an
unvalidated object downstream.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from clinic_rag.domain.models import DomainModel


class ClassifyOut(DomainModel):
    """Domain and policy signals detected by the ``classify`` task."""

    domain: Literal["in_domain", "out_of_domain"] = "in_domain"
    medical_advice: bool = False
    emergency: bool = False
    needs_decomposition: bool = False


class RewriteOut(DomainModel):
    """Standalone question plus the sub-queries fanned out by LangGraph ``Send``."""

    standalone_query: str = Field(min_length=1)
    sub_queries: list[str] = Field(default_factory=list)


class GradeItem(DomainModel):
    """Relevance verdict for one retrieved chunk."""

    chunk_id: str = Field(min_length=1)
    relevant: bool
    reason: str = ""


class GradeOut(DomainModel):
    """Batched relevance verdicts for the ``grade`` task."""

    grades: list[GradeItem] = Field(default_factory=list)


class RequeryOut(DomainModel):
    """Replacement queries produced by the bounded ``requery`` loop."""

    queries: list[str] = Field(default_factory=list)


class GenerateOut(DomainModel):
    """Answer text with inline ``[n]`` citation markers."""

    answer: str = Field(min_length=1)


class GroundednessVerdictOut(DomainModel):
    """Judge verdict for one answer sentence."""

    index: int = Field(ge=0)
    supported: bool
    reason: str = ""


class JudgeGroundednessOut(DomainModel):
    """Sentence-level groundedness verdicts (can only remove support)."""

    verdicts: list[GroundednessVerdictOut] = Field(default_factory=list)


class JudgeAnswerOut(DomainModel):
    """Overall answer verdict used for calibration and evaluation."""

    correct: bool
    completeness: float = Field(default=0.0, ge=0.0, le=1.0)
    reason: str = ""


__all__ = [
    "ClassifyOut",
    "GenerateOut",
    "GradeItem",
    "GradeOut",
    "GroundednessVerdictOut",
    "JudgeAnswerOut",
    "JudgeGroundednessOut",
    "RequeryOut",
    "RewriteOut",
]
