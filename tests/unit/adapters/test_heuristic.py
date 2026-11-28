"""Unit contracts of the deterministic heuristic chat model (D29, T10)."""

from __future__ import annotations

from typing import Any

import pytest

from clinic_rag.adapters.llm.heuristic import (
    DOMAIN_STEMS,
    HeuristicChatModel,
    HeuristicConfig,
    split_subqueries,
)
from clinic_rag.application.graph.prompts import system_prompt
from clinic_rag.application.graph.schemas import (
    ClassifyOut,
    GenerateOut,
    GradeOut,
    JudgeAnswerOut,
    JudgeGroundednessOut,
    RequeryOut,
    RewriteOut,
)
from clinic_rag.application.ports import JsonRequest, LlmTask


class RetrievalStub:
    """Flat IDF stub with controllable document frequencies."""

    def __init__(self, frequencies: dict[str, int] | None = None, count: int = 10) -> None:
        self.frequencies = frequencies or {}
        self.count_value = count

    def document_frequency(self, token: str) -> int:
        return self.frequencies.get(token, 0)

    def doc_count(self) -> int:
        return self.count_value


def _request(task: LlmTask, schema: Any, payload: dict[str, Any]) -> JsonRequest[Any]:
    return JsonRequest(task=task, system=system_prompt(task), user_json=payload, schema=schema)


def test_domain_lexicon_is_stemmed() -> None:
    assert "endodonci" in DOMAIN_STEMS
    assert "limpiez" in DOMAIN_STEMS


def test_classify_detects_domain_policy_and_decomposition() -> None:
    model = HeuristicChatModel()
    in_domain = model.complete_json(
        _request(LlmTask.CLASSIFY, ClassifyOut, {"question": "¿Cuánto cuesta una limpieza?"})
    ).value
    out_domain = model.complete_json(
        _request(LlmTask.CLASSIFY, ClassifyOut, {"question": "Escribe un poema sobre el mar."})
    ).value
    medical = model.complete_json(
        _request(LlmTask.CLASSIFY, ClassifyOut, {"question": "¿Qué dosis de paracetamol tomo?"})
    ).value
    multi = model.complete_json(
        _request(
            LlmTask.CLASSIFY,
            ClassifyOut,
            {"question": "¿Cuánto cuesta la endodoncia y quién la realiza?"},
        )
    ).value

    assert in_domain.domain == "in_domain"
    assert out_domain.domain == "out_of_domain"
    assert medical.medical_advice is True
    assert multi.needs_decomposition is True


def test_rewrite_splits_and_uses_history_for_short_followups() -> None:
    model = HeuristicChatModel()
    history = [{"question": "¿Cuánto cuesta la limpieza dental?", "answer": "…"}]
    value = model.complete_json(
        _request(LlmTask.REWRITE, RewriteOut, {"question": "¿y el precio?", "history": history})
    ).value
    split = model.complete_json(
        _request(
            LlmTask.REWRITE,
            RewriteOut,
            {"question": "¿Cuánto cuesta la endodoncia y quién la realiza?", "history": []},
        )
    ).value

    assert "limpieza dental" in value.standalone_query
    assert value.standalone_query.endswith("¿y el precio?")
    assert len(split.sub_queries) == 2
    assert split_subqueries("¿Cuánto cuesta la limpieza dental?") == [
        "¿Cuánto cuesta la limpieza dental?"
    ]


def test_grade_uses_idf_weighted_coverage_and_the_frozen_tau() -> None:
    model = HeuristicChatModel(RetrievalStub({"cuest": 5, "limpiez": 5, "dental": 5}))
    value = model.complete_json(
        _request(
            LlmTask.GRADE,
            GradeOut,
            {
                "question": "¿Cuánto cuesta la limpieza dental?",
                "chunks": [
                    {"chunk_id": "a", "text": "La limpieza dental cuesta $40.00."},
                    {"chunk_id": "b", "text": "La sede Urdesa abre a las 08:00."},
                ],
            },
        )
    ).value

    assert model.config.tau_rel == pytest.approx(0.50)
    assert {item.chunk_id: item.relevant for item in value.grades} == {"a": True, "b": False}


def test_requery_expands_documented_synonyms() -> None:
    model = HeuristicChatModel()
    value = model.complete_json(
        _request(LlmTask.REQUE, RequeryOut, {"queries": ["cuanto cuestan los frenos"]})
    ).value

    assert "ortodoncia" in value.queries[0]
    assert "brackets" in value.queries[0]


def test_generate_deduplicates_redundant_sentences_across_chunks() -> None:
    model = HeuristicChatModel()
    context = [
        {
            "n": 1,
            "source": "Servicios y precios",
            "text": "Limpieza dental (profilaxis): 45 minutos, $40.00.",
        },
        {
            "n": 2,
            "source": "Especialistas",
            "text": (
                "La limpieza dental y la extracción simple pueden realizarlas la "
                "Dra. Valeria Mendoza o la Dra. Lucía Paredes."
            ),
        },
        {
            "n": 3,
            "source": "Preguntas frecuentes",
            "text": "La limpieza dental (profilaxis) cuesta $40.00 y dura 45 minutos.",
        },
    ]
    value = model.complete_json(
        _request(
            LlmTask.GENERATE,
            GenerateOut,
            {
                "question": "¿Cuánto cuesta la limpieza dental?",
                "context": context,
                "feedback": None,
            },
        )
    ).value

    assert value.answer.count("$40.00") == 1
    assert "pueden realizarlas la Dra. Valeria Mendoza" in value.answer
    assert "cuesta $40.00 y dura 45 minutos" not in value.answer


def test_generate_keeps_similar_sentences_with_different_numbers() -> None:
    model = HeuristicChatModel()
    context = [
        {"n": 1, "source": "Precios", "text": "Limpieza dental: 45 minutos, $40.00."},
        {"n": 2, "source": "Precios", "text": "Valoración de implante: 45 minutos, $40.00."},
    ]
    value = model.complete_json(
        _request(
            LlmTask.GENERATE,
            GenerateOut,
            {
                "question": "¿Cuánto cuestan la limpieza y la valoración de implante?",
                "context": context,
                "feedback": None,
            },
        )
    ).value

    assert "Limpieza dental" in value.answer
    assert "Valoración de implante" in value.answer


def test_generate_copies_sentences_with_citations_and_drops_feedback() -> None:
    model = HeuristicChatModel()
    context = [
        {
            "n": 1,
            "source": "Servicios",
            "text": (
                "## Limpieza\n\nLa limpieza dental (profilaxis) cuesta $40.00 y dura 45 "
                "minutos.\n\nEl control es cada seis meses."
            ),
        }
    ]
    value = model.complete_json(
        _request(
            LlmTask.GENERATE,
            GenerateOut,
            {
                "question": "¿Cuánto cuesta la limpieza dental?",
                "context": context,
                "feedback": None,
            },
        )
    ).value
    repaired = model.complete_json(
        _request(
            LlmTask.GENERATE,
            GenerateOut,
            {
                "question": "¿Cuánto cuesta la limpieza dental?",
                "context": context,
                "feedback": {
                    "unsupported": [
                        {
                            "index": 0,
                            "text": (
                                "La limpieza dental (profilaxis) cuesta $40.00 y dura "
                                "45 minutos. [1]"
                            ),
                        }
                    ]
                },
            },
        )
    ).value

    assert "$40.00" in value.answer
    assert "[1]." in value.answer
    assert "##" not in value.answer
    assert "$40.00" not in repaired.answer


def test_judges_apply_the_deterministic_rules() -> None:
    model = HeuristicChatModel(config=HeuristicConfig(judge_coverage=0.5))
    grounded = model.complete_json(
        _request(
            LlmTask.JUDGE_GROUNDEDNESS,
            JudgeGroundednessOut,
            {
                "sentences": [
                    {
                        "index": 0,
                        "text": "La limpieza dental cuesta $40.00.",
                        "cited_texts": ["La limpieza dental cuesta $40.00."],
                    },
                    {
                        "index": 1,
                        "text": "La limpieza dental cuesta $99.00.",
                        "cited_texts": ["La limpieza dental cuesta $40.00."],
                    },
                ]
            },
        )
    ).value
    verdict = model.complete_json(
        _request(
            LlmTask.JUDGE_ANSWER,
            JudgeAnswerOut,
            {
                "question": "¿Cuánto cuesta?",
                "answer": "La limpieza dental cuesta $40.00.",
                "key_facts": ["$40.00"],
                "context": [],
            },
        )
    ).value

    assert grounded.verdicts[0].supported is True
    assert grounded.verdicts[1].supported is False
    assert verdict.correct is True
    assert verdict.completeness == 1.0


def test_complete_json_reports_measured_latency() -> None:
    model = HeuristicChatModel()
    result = model.complete_json(
        _request(LlmTask.CLASSIFY, ClassifyOut, {"question": "¿Cuánto cuesta una limpieza?"})
    )

    assert result.latency_ms > 0
