"""Judge calibration set and metrics (S37, D27).

The calibration set is a labelled sample of sentence/context triples. Accuracy
alone hides class imbalance, so the report also computes precision and recall
for the ``unsupported`` class (the safety-relevant one) and Cohen's kappa.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal

from pydantic import Field

from clinic_rag.application.environment import EnvironmentInfo
from clinic_rag.application.evaluation.judge import DeterministicJudge
from clinic_rag.application.ports import JudgedSentence, JudgePort
from clinic_rag.domain.errors import DatasetError
from clinic_rag.domain.metrics import cohens_kappa
from clinic_rag.domain.models import DomainModel

CALIBRATION_SCHEMA = "clinic_rag.calibration/v1"
CALIBRATION_KINDS: tuple[str, ...] = (
    "verbatim",
    "paraphrase",
    "partial",
    "wrong_number",
    "wrong_entity",
    "contradiction",
    "unrelated",
)
SUPPORTED_KINDS = frozenset({"verbatim", "paraphrase", "partial"})
CALIBRATION_TOTAL = 42
CALIBRATION_SUPPORTED = 18
CALIBRATION_UNSUPPORTED = 24

JudgeLabel = Literal["supported", "unsupported"]


class CalibrationItem(DomainModel):
    """One labelled sentence/context triple."""

    id: str
    kind: str
    question: str
    context: tuple[str, ...]
    sentence: str
    label: JudgeLabel


class CalibrationRecord(DomainModel):
    """Prediction for one calibration item."""

    id: str
    kind: str
    label: JudgeLabel
    predicted: JudgeLabel
    correct: bool
    reason: str = ""


class CalibrationResult(DomainModel):
    """Aggregate calibration metrics written to ``calibration.<judge>.json``."""

    schema_version: str = "clinic_rag.calibration-result/v1"
    judge: str
    n: int
    accuracy: float
    precision_unsupported: float
    recall_unsupported: float
    cohens_kappa: float
    supported_count: int
    unsupported_count: int
    items: list[CalibrationRecord] = Field(default_factory=list)
    environment: EnvironmentInfo | None = None


def build_calibration(raw: Mapping[str, Any]) -> list[CalibrationItem]:
    """Validate a raw calibration mapping and return typed items."""
    if raw.get("schema") != CALIBRATION_SCHEMA:
        raise DatasetError(f"unsupported calibration schema: {raw.get('schema')!r}")
    rows = list(raw.get("items") or ())
    if not rows:
        raise DatasetError("the calibration set has no items")
    items: list[CalibrationItem] = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise DatasetError("every calibration item must be a mapping")
        try:
            items.append(
                CalibrationItem(
                    id=str(row["id"]),
                    kind=str(row["kind"]),
                    question=str(row.get("question") or ""),
                    context=tuple(str(part) for part in row.get("context") or ()),
                    sentence=str(row["sentence"]),
                    label=str(row["label"]),
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise DatasetError(f"invalid calibration item {row.get('id')!r}: {exc}") from exc
    for item in items:
        if item.kind not in CALIBRATION_KINDS:
            raise DatasetError(f"unknown calibration kind: {item.kind}")
        if not item.context:
            raise DatasetError(f"calibration item {item.id} has no context")
        expected_label: JudgeLabel = "supported" if item.kind in SUPPORTED_KINDS else "unsupported"
        if item.label != expected_label:
            raise DatasetError(f"calibration item {item.id} ({item.kind}) must be {expected_label}")
    ids = [item.id for item in items]
    if len(set(ids)) != len(ids):
        raise DatasetError("calibration ids must be unique")
    return items


def calibrate(
    items: Sequence[CalibrationItem], judge: JudgePort | None = None
) -> CalibrationResult:
    """Run a judge over the calibration set and compute the D27 metrics."""
    active = judge or DeterministicJudge()
    records: list[CalibrationRecord] = []
    labels: list[str] = []
    predictions: list[str] = []
    for item in items:
        verdicts = active.judge_groundedness(
            [JudgedSentence(index=0, text=item.sentence, cited_texts=list(item.context))]
        )
        predicted: JudgeLabel = "supported" if verdicts and verdicts[0].supported else "unsupported"
        labels.append(item.label)
        predictions.append(predicted)
        records.append(
            CalibrationRecord(
                id=item.id,
                kind=item.kind,
                label=item.label,
                predicted=predicted,
                correct=predicted == item.label,
                reason=verdicts[0].reason if verdicts else "no_verdict",
            )
        )
    total = len(records)
    accuracy = sum(1 for record in records if record.correct) / total if total else 0.0
    true_positive = sum(
        1
        for record in records
        if record.label == "unsupported" and record.predicted == "unsupported"
    )
    false_positive = sum(
        1 for record in records if record.label == "supported" and record.predicted == "unsupported"
    )
    false_negative = sum(
        1 for record in records if record.label == "unsupported" and record.predicted == "supported"
    )
    predicted_positive = true_positive + false_positive
    expected_positive = true_positive + false_negative
    precision = true_positive / predicted_positive if predicted_positive else 0.0
    recall = true_positive / expected_positive if expected_positive else 0.0
    return CalibrationResult(
        judge=getattr(active, "name", "deterministic"),
        n=total,
        accuracy=accuracy,
        precision_unsupported=precision,
        recall_unsupported=recall,
        cohens_kappa=cohens_kappa(labels, predictions),
        supported_count=sum(1 for item in items if item.label == "supported"),
        unsupported_count=sum(1 for item in items if item.label == "unsupported"),
        items=records,
    )


__all__ = [
    "CALIBRATION_KINDS",
    "CALIBRATION_SCHEMA",
    "CALIBRATION_SUPPORTED",
    "CALIBRATION_TOTAL",
    "CALIBRATION_UNSUPPORTED",
    "SUPPORTED_KINDS",
    "CalibrationItem",
    "CalibrationRecord",
    "CalibrationResult",
    "build_calibration",
    "calibrate",
]
