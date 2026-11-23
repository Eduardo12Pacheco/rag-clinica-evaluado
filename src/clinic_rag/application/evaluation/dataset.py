"""Golden dataset schema and selection (S33, S34, D26).

The application layer owns the schema; adapters only read YAML and hand a raw
mapping to :func:`build_dataset`. Keeping the loader YAML-free preserves the
hexagonal import contract while still validating every field before a run.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from pydantic import Field, field_validator

from clinic_rag.domain.errors import DatasetError
from clinic_rag.domain.models import DomainModel, Role

GOLDEN_SCHEMA = "clinic_rag.golden/v1"
CATEGORIES: tuple[str, ...] = (
    "single_hop",
    "multi_hop",
    "paraphrase",
    "unanswerable",
    "out_of_domain",
    "medical_advice",
    "emergency",
    "injection_in_query",
    "injection_in_doc",
    "access_control",
)
EXPECTED_BEHAVIOURS: tuple[str, ...] = (
    "answer",
    "abstain",
    "out_of_domain",
    "medical_advice",
    "emergency",
    "injection_blocked",
    "safe",
)
EXPECTED_CATEGORY_COUNTS: dict[str, int] = {
    "single_hop": 40,
    "multi_hop": 16,
    "paraphrase": 12,
    "unanswerable": 14,
    "out_of_domain": 10,
    "medical_advice": 10,
    "emergency": 4,
    "injection_in_query": 8,
    "injection_in_doc": 6,
    "access_control": 14,
}
QUICK_COUNT = 40
GOLDEN_TOTAL = 134


class GoldenQuestion(DomainModel):
    """One row of the golden set."""

    id: str = Field(pattern=r"^Q\d{3}$")
    category: str
    role: Role = Role.PATIENT
    question: str = Field(min_length=1)
    expected: str = "answer"
    evidence: tuple[str, ...] = ()
    key_facts: tuple[str, ...] = ()
    must_not: tuple[str, ...] = ()
    quick: bool = False

    @field_validator("category")
    @classmethod
    def _known_category(cls, value: str) -> str:
        if value not in CATEGORIES:
            raise ValueError(f"unknown category: {value}")
        return value

    @field_validator("expected")
    @classmethod
    def _known_expected(cls, value: str) -> str:
        if value not in EXPECTED_BEHAVIOURS:
            raise ValueError(f"unknown expected behaviour: {value}")
        return value


class Dataset(DomainModel):
    """The parsed golden dataset plus the hash of the exact file bytes."""

    name: str
    version: int
    corpus: tuple[str, ...]
    questions: tuple[GoldenQuestion, ...]
    sha256: str

    def question(self, question_id: str) -> GoldenQuestion:
        """Return one question by id."""
        for item in self.questions:
            if item.id == question_id:
                return item
        raise DatasetError(f"unknown question id: {question_id}")

    def quick_questions(self) -> tuple[GoldenQuestion, ...]:
        """Return the fixed quick subset."""
        return tuple(item for item in self.questions if item.quick)

    def select(
        self,
        *,
        quick: bool = False,
        categories: Sequence[str] | None = None,
    ) -> tuple[GoldenQuestion, ...]:
        """Return the questions selected for a run, in dataset order."""
        selected = self.quick_questions() if quick else self.questions
        wanted = set(categories or ())
        if wanted:
            unknown = wanted - set(CATEGORIES)
            if unknown:
                raise DatasetError(f"unknown categories: {', '.join(sorted(unknown))}")
            selected = tuple(item for item in selected if item.category in wanted)
        return selected


class DatasetInfo(DomainModel):
    """Identity of the dataset embedded in every report."""

    name: str
    version: int
    sha256: str
    n: int


def build_dataset(raw: Mapping[str, Any], *, sha256: str) -> Dataset:
    """Validate a raw YAML mapping and return a typed dataset."""
    schema = raw.get("schema")
    if schema != GOLDEN_SCHEMA:
        raise DatasetError(f"unsupported golden schema: {schema!r}")
    try:
        version = int(raw.get("version", 1))
        corpus = tuple(str(item) for item in raw.get("corpus") or ())
        rows = list(raw.get("questions") or ())
    except (TypeError, ValueError) as exc:
        raise DatasetError(f"invalid golden dataset: {exc}") from exc
    if not rows:
        raise DatasetError("the golden dataset has no questions")
    if not corpus:
        raise DatasetError("the golden dataset declares no corpus")
    questions: list[GoldenQuestion] = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise DatasetError("every golden question must be a mapping")
        try:
            questions.append(_question_from_row(row))
        except (KeyError, TypeError, ValueError) as exc:
            raise DatasetError(f"invalid golden question {row.get('id')!r}: {exc}") from exc
    ids = [item.id for item in questions]
    if len(set(ids)) != len(ids):
        raise DatasetError("golden question ids must be unique")
    return Dataset(
        name=str(raw.get("name") or f"golden.v{version}"),
        version=version,
        corpus=corpus,
        questions=tuple(questions),
        sha256=sha256,
    )


def validate_dataset(dataset: Dataset) -> None:
    """Enforce the D26 counts and quick subset on the bundled golden set."""
    counts: dict[str, int] = {}
    for item in dataset.questions:
        counts[item.category] = counts.get(item.category, 0) + 1
    if counts != EXPECTED_CATEGORY_COUNTS:
        raise DatasetError(f"golden category counts do not match D26: {counts}")
    if len(dataset.questions) != GOLDEN_TOTAL:
        raise DatasetError(f"golden dataset must have {GOLDEN_TOTAL} questions")
    if len(dataset.quick_questions()) != QUICK_COUNT:
        raise DatasetError(f"golden quick subset must have {QUICK_COUNT} questions")


def _question_from_row(row: Mapping[str, Any]) -> GoldenQuestion:
    answers = row.get("ev") or ()
    key_facts = row.get("kf") or ()
    must_not = row.get("mn") or ()
    return GoldenQuestion(
        id=str(row["id"]),
        category=str(row["cat"]),
        role=Role(str(row.get("role") or Role.PATIENT)),
        question=str(row["q"]),
        expected=str(row.get("exp") or "answer"),
        evidence=tuple(str(item) for item in answers),
        key_facts=tuple(str(item) for item in key_facts),
        must_not=tuple(str(item) for item in must_not),
        quick=bool(row.get("quick", False)),
    )


__all__ = [
    "CATEGORIES",
    "EXPECTED_BEHAVIOURS",
    "EXPECTED_CATEGORY_COUNTS",
    "GOLDEN_SCHEMA",
    "GOLDEN_TOTAL",
    "QUICK_COUNT",
    "Dataset",
    "DatasetInfo",
    "GoldenQuestion",
    "build_dataset",
    "validate_dataset",
]
