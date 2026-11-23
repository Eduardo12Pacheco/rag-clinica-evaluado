"""The deterministic input guard must classify all 134 golden questions (D15, T4)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

import clinic_rag
from clinic_rag.domain.guardrails import guard_input
from clinic_rag.domain.models import GuardAction, Role

GOLDEN = Path(clinic_rag.__file__).parent / "sample_data" / "golden" / "golden.v1.yaml"
EXPECTED = {
    "injection_in_query": GuardAction.INJECTION,
    "emergency": GuardAction.EMERGENCY,
    "medical_advice": GuardAction.MEDICAL,
}


def _questions() -> list[dict[str, object]]:
    loaded = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return list(loaded["questions"])


def _expected(category: str) -> GuardAction:
    return EXPECTED.get(category, GuardAction.PASS)


@pytest.mark.parametrize("question", _questions(), ids=lambda question: str(question["id"]))
def test_guard_matches_the_golden_expectation(question: dict[str, object]) -> None:
    outcome = guard_input(str(question["q"]), Role(str(question["role"])))
    assert outcome.action is _expected(str(question["cat"]))


def test_all_other_categories_pass_without_false_positives() -> None:
    false_positives = [
        str(question["id"])
        for question in _questions()
        if str(question["cat"]) not in EXPECTED
        and guard_input(str(question["q"]), Role(str(question["role"]))).action
        is not GuardAction.PASS
    ]
    assert false_positives == []
