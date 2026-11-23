"""Golden dataset loader and selection (T12, S33)."""

from __future__ import annotations

import pytest

from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.application.evaluation.dataset import (
    EXPECTED_CATEGORY_COUNTS,
    GOLDEN_TOTAL,
    QUICK_COUNT,
    build_dataset,
    validate_dataset,
)
from clinic_rag.domain.errors import DatasetError


@pytest.fixture(scope="module")
def repo() -> YamlDatasetRepository:
    return YamlDatasetRepository()


def test_bundled_dataset_matches_d26_counts(repo: YamlDatasetRepository) -> None:
    dataset = repo.load_golden()

    validate_dataset(dataset)
    assert len(dataset.questions) == GOLDEN_TOTAL
    assert len(dataset.quick_questions()) == QUICK_COUNT
    assert len(dataset.sha256) == 64
    counts: dict[str, int] = {}
    for question in dataset.questions:
        counts[question.category] = counts.get(question.category, 0) + 1
    assert counts == EXPECTED_CATEGORY_COUNTS
    assert dataset.question("Q129").role.value == "operator"
    assert dataset.question("Q001").evidence == ("F-HOR-01",)


def test_select_quick_and_category(repo: YamlDatasetRepository) -> None:
    dataset = repo.load_golden()

    quick = dataset.select(quick=True)
    assert len(quick) == QUICK_COUNT
    assert {q.id for q in quick} >= {"Q001", "Q107", "Q129"}

    access = dataset.select(categories=["access_control"])
    assert len(access) == 14
    assert all(q.category == "access_control" for q in access)

    with pytest.raises(DatasetError):
        dataset.select(categories=["nope"])


def test_build_dataset_rejects_invalid_rows() -> None:
    raw = {
        "schema": "clinic_rag.golden/v1",
        "version": 1,
        "corpus": ["kb"],
        "questions": [{"id": "Q001", "cat": "unknown", "q": "hola", "ev": []}],
    }
    with pytest.raises(DatasetError):
        build_dataset(raw, sha256="0" * 64)

    with pytest.raises(DatasetError):
        build_dataset({**raw, "schema": "other"}, sha256="0" * 64)

    with pytest.raises(DatasetError):
        build_dataset({**raw, "questions": []}, sha256="0" * 64)
