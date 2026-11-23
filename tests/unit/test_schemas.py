"""Structured output schemas for every ``LlmTask`` (D12)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from clinic_rag.application.graph.schemas import (
    ClassifyOut,
    GenerateOut,
    GradeOut,
    JudgeAnswerOut,
    JudgeGroundednessOut,
    RequeryOut,
    RewriteOut,
)


def test_classify_out_accepts_the_graph_shape() -> None:
    parsed = ClassifyOut.model_validate(
        {
            "domain": "in_domain",
            "medical_advice": False,
            "emergency": False,
            "needs_decomposition": True,
        }
    )
    assert parsed.domain == "in_domain"
    assert parsed.needs_decomposition is True


def test_rewrite_out_parses_standalone_and_sub_queries() -> None:
    parsed = RewriteOut.model_validate(
        {"standalone_query": "¿Cuánto cuesta la limpieza?", "sub_queries": ["limpieza", "precio"]}
    )
    assert parsed.standalone_query == "¿Cuánto cuesta la limpieza?"
    assert parsed.sub_queries == ["limpieza", "precio"]


def test_grade_out_parses_chunk_verdicts() -> None:
    parsed = GradeOut.model_validate(
        {
            "grades": [
                {"chunk_id": "a:v1:0000:deadbeef", "relevant": True},
                {"chunk_id": "b:v1:0000:cafebabe", "relevant": False, "reason": "off topic"},
            ]
        }
    )
    assert [item.relevant for item in parsed.grades] == [True, False]


def test_requery_out_parses_replacement_queries() -> None:
    assert RequeryOut.model_validate({"queries": ["precio limpieza"]}).queries == [
        "precio limpieza"
    ]


def test_generate_out_parses_the_answer_text() -> None:
    assert GenerateOut.model_validate({"answer": "La limpieza cuesta $40.00 [1]."}).answer


def test_judge_groundedness_out_parses_verdicts() -> None:
    parsed = JudgeGroundednessOut.model_validate(
        {"verdicts": [{"index": 0, "supported": True}, {"index": 1, "supported": False}]}
    )
    assert [verdict.supported for verdict in parsed.verdicts] == [True, False]


def test_judge_answer_out_bounds_completeness() -> None:
    parsed = JudgeAnswerOut.model_validate({"correct": True, "completeness": 0.75})
    assert parsed.completeness == 0.75
    with pytest.raises(ValidationError):
        JudgeAnswerOut.model_validate({"correct": True, "completeness": 1.5})


@pytest.mark.parametrize(
    "schema",
    [ClassifyOut, RewriteOut, GradeOut, RequeryOut, GenerateOut, JudgeGroundednessOut],
)
def test_schemas_reject_unknown_fields(schema: type) -> None:
    with pytest.raises(ValidationError):
        schema.model_validate({"unexpected": 1})
