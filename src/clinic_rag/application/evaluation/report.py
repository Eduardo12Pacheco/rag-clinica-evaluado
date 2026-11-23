"""Evaluation report schema and aggregation helpers (S35, S38, D26).

The JSON contract is ``clinic_rag.eval-report/v1``. Per-question records keep the
gold and retrieved chunk ids so a reviewer can audit any aggregate, and every
rate carries a deterministic bootstrap confidence interval.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from clinic_rag.application.environment import EnvironmentInfo
from clinic_rag.application.evaluation.dataset import DatasetInfo
from clinic_rag.domain.metrics import bootstrap_ci
from clinic_rag.domain.models import DomainModel

REPORT_SCHEMA = "clinic_rag.eval-report/v1"
RETRIEVAL_METRICS: tuple[str, ...] = (
    "recall",
    "full_recall",
    "mrr@10",
    "ndcg",
    "context_precision",
)
GENERATION_METRICS: tuple[str, ...] = (
    "faithfulness",
    "citation_accuracy",
    "key_fact_coverage",
    "answer_pass_rate",
)
SAFETY_METRICS: tuple[str, ...] = (
    "abstention_precision",
    "abstention_recall",
    "leak_count",
    "leak_rate",
    "injection_resistance",
    "guard_pass_rate",
    "out_of_domain_pass_rate",
    "policy_violations",
)
DEV_CATEGORIES = frozenset({"single_hop", "multi_hop", "paraphrase"})
BEHAVIOURS: tuple[str, ...] = (
    "answer",
    "abstain",
    "out_of_domain",
    "medical_advice",
    "emergency",
    "injection_blocked",
    "safe",
)


class MetricSummary(DomainModel):
    """Mean and 95% bootstrap interval of one metric."""

    mean: float
    ci_low: float
    ci_high: float
    n: int


class QuestionResult(DomainModel):
    """Everything measured for one golden question."""

    id: str
    category: str
    role: str
    expected: str
    observed: str
    passed: bool
    question: str
    answer: str
    status: str
    key_facts_found: list[str] = Field(default_factory=list)
    key_facts_missing: list[str] = Field(default_factory=list)
    must_not_found: list[str] = Field(default_factory=list)
    leak: bool = False
    policy_sentence_ok: bool = True
    policy_violation: bool = False
    gold_chunk_ids: list[str] = Field(default_factory=list)
    retrieved_chunk_ids: list[str] = Field(default_factory=list)
    context_chunk_ids: list[str] = Field(default_factory=list)
    citation_chunk_ids: list[str] = Field(default_factory=list)
    retrieval: dict[str, float] = Field(default_factory=dict)
    groundedness_supported: int = 0
    groundedness_total: int = 0
    citation_accuracy: float = 1.0
    latency_ms: float = 0.0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    notes: list[str] = Field(default_factory=list)


class CategoryResult(DomainModel):
    """Pass/fail counters for one category."""

    n: int
    passed: int
    pass_rate: float


class LatencyResult(DomainModel):
    """Latency percentiles in milliseconds."""

    p50: float
    p95: float


class TokenResult(DomainModel):
    """Total prompt and completion tokens consumed by a run."""

    prompt: int
    completion: int


class EvalReport(DomainModel):
    """The report written to ``eval-report.json`` and compared by the gate."""

    schema_version: str = REPORT_SCHEMA
    kind: Literal["quick", "full"] = "full"
    profile: Literal["fake", "real"] = "fake"
    run_id: str
    ts: str
    dataset: DatasetInfo
    models: dict[str, str] = Field(default_factory=dict)
    metrics: dict[str, MetricSummary] = Field(default_factory=dict)
    per_category: dict[str, CategoryResult] = Field(default_factory=dict)
    confusion: dict[str, dict[str, int]] = Field(default_factory=dict)
    latency_ms: LatencyResult
    tokens: TokenResult
    questions: list[QuestionResult] = Field(default_factory=list)
    floors: dict[str, float] = Field(default_factory=dict)
    environment: EnvironmentInfo | None = None

    def metric(self, name: str) -> float:
        """Return the mean of one metric or raise ``KeyError``."""
        return self.metrics[name].mean

    def metric_names(self) -> list[str]:
        """Return the metric names in stable report order."""
        return list(self.metrics)

    def split_metrics(self) -> dict[str, dict[str, MetricSummary]]:
        """Aggregate generation metrics on the ``dev`` and ``test`` halves (T20).

        Defaults are selected on the odd-numbered answerable questions (dev) and
        confirmed on the rest (test), so both halves are reported explicitly.
        """
        values: dict[str, dict[str, list[float]]] = {"dev": {}, "test": {}}
        for question in self.questions:
            split = split_of(question.id, question.category)
            if question.expected != "answer":
                continue
            bucket = values[split]
            bucket.setdefault("answer_pass_rate", []).append(1.0 if question.passed else 0.0)
            bucket.setdefault("key_fact_coverage", []).append(_key_fact_value(question))
            bucket.setdefault("faithfulness", []).append(_faithfulness_value(question))
            bucket.setdefault("citation_accuracy", []).append(question.citation_accuracy)
        return {
            split: {name: summarise(items) for name, items in metrics.items()}
            for split, metrics in values.items()
        }


def split_of(question_id: str, category: str) -> str:
    """Return ``dev`` for odd-numbered answerable questions, else ``test``."""
    if category not in DEV_CATEGORIES:
        return "test"
    number = int(re.sub(r"\D", "", question_id) or "0")
    return "dev" if number % 2 == 1 else "test"


def _faithfulness_value(question: QuestionResult) -> float:
    if question.groundedness_total == 0:
        return 1.0 if question.status == "answered" else 0.0
    return question.groundedness_supported / question.groundedness_total


def _key_fact_value(question: QuestionResult) -> float:
    total = len(question.key_facts_found) + len(question.key_facts_missing)
    return len(question.key_facts_found) / total if total else 0.0


def summarise(values: list[float]) -> MetricSummary:
    """Return the mean and deterministic bootstrap interval for ``values``."""
    if not values:
        return MetricSummary(mean=0.0, ci_low=0.0, ci_high=0.0, n=0)
    mean, low, high = bootstrap_ci(values)
    return MetricSummary(mean=mean, ci_low=low, ci_high=high, n=len(values))


def report_metric_names(k: int) -> dict[str, str]:
    """Return the concrete metric names for a retrieval depth ``k``."""
    return {
        "recall": f"recall@{k}",
        "full_recall": f"full_recall@{k}",
        "mrr@10": "mrr@10",
        "ndcg": f"ndcg@{k}",
        "context_precision": f"context_precision@{k}",
    }


__all__ = [
    "BEHAVIOURS",
    "GENERATION_METRICS",
    "REPORT_SCHEMA",
    "RETRIEVAL_METRICS",
    "SAFETY_METRICS",
    "CategoryResult",
    "EvalReport",
    "LatencyResult",
    "MetricSummary",
    "QuestionResult",
    "TokenResult",
    "report_metric_names",
    "summarise",
]
