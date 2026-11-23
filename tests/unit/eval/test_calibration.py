"""Judge calibration set and metrics (T12, S37, D27)."""

from __future__ import annotations

from collections import Counter

import pytest

from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.application.evaluation.calibration import (
    CALIBRATION_TOTAL,
    build_calibration,
    calibrate,
)
from clinic_rag.application.evaluation.judge import DeterministicJudge
from clinic_rag.domain.errors import DatasetError


@pytest.fixture(scope="module")
def items():
    return YamlDatasetRepository().load_calibration()


def test_calibration_set_shape(items) -> None:
    assert len(items) == CALIBRATION_TOTAL
    kinds = Counter(item.kind for item in items)
    assert set(kinds.values()) == {6}
    assert sum(1 for item in items if item.label == "supported") == 18
    assert sum(1 for item in items if item.label == "unsupported") == 24


def test_deterministic_calibration_accuracy(items) -> None:
    result = calibrate(items, DeterministicJudge())

    assert result.n == CALIBRATION_TOTAL
    assert result.accuracy >= 0.80
    assert result.cohens_kappa >= 0.6
    assert result.precision_unsupported >= 0.80
    assert result.recall_unsupported >= 0.80
    assert len(result.items) == CALIBRATION_TOTAL


def test_build_calibration_rejects_wrong_label() -> None:
    raw = {
        "schema": "clinic_rag.calibration/v1",
        "items": [
            {
                "id": "X1",
                "kind": "wrong_number",
                "context": ["c"],
                "sentence": "s",
                "label": "supported",
            }
        ],
    }
    with pytest.raises(DatasetError):
        build_calibration(raw)
