"""Deterministic and LLM judges (T12, S37)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from clinic_rag.application.evaluation.judge import DeterministicJudge, LlmJudge, coverage, digits
from clinic_rag.application.graph.schemas import (
    GroundednessVerdictOut,
    JudgeGroundednessOut,
)
from clinic_rag.application.ports import (
    AnswerVerdict,
    JsonRequest,
    JsonResult,
    JudgedSentence,
    LlmTask,
)
from clinic_rag.domain.models import TokenUsage


class StubChat:
    """Minimal chat model returning fixed structured payloads."""

    name = "stub"

    def __init__(self, payload: dict[str, Any]) -> None:
        self.payload = payload
        self.requests: list[JsonRequest[Any]] = []

    def complete_json(self, request: JsonRequest[Any]) -> JsonResult[Any]:
        self.requests.append(request)
        return JsonResult(
            value=request.schema.model_validate(self.payload),
            usage=TokenUsage(prompt=1, completion=1),
            latency_ms=0.0,
            raw="{}",
        )


def test_coverage_and_digits() -> None:
    assert coverage("La limpieza dental cuesta $40.00.", "Limpieza dental: $40.00") >= 0.6
    assert digits("Cuesta $1,234.50 y dura 45 minutos") == {"123450", "45"}
    assert digits("sin números") == set()


def test_deterministic_judge_supports_and_rejects() -> None:
    judge = DeterministicJudge()
    sentences = [
        JudgedSentence(
            index=0,
            text="La limpieza dental cuesta $40.00 y dura 45 minutos.",
            cited_texts=["La limpieza dental cuesta $40.00 y dura 45 minutos."],
        ),
        JudgedSentence(
            index=1,
            text="La limpieza dental cuesta $14.00 y dura 45 minutos.",
            cited_texts=["La limpieza dental cuesta $40.00 y dura 45 minutos."],
        ),
    ]

    verdicts = judge.judge_groundedness(sentences)

    assert verdicts[0].supported is True
    assert verdicts[1].supported is False
    assert verdicts[1].reason == "deterministic_coverage"


def test_deterministic_judge_ignores_inline_citation_markers() -> None:
    judge = DeterministicJudge()

    verdicts = judge.judge_groundedness(
        [
            JudgedSentence(
                index=0,
                text="La limpieza dental cuesta $40.00 y dura 45 minutos [1].",
                cited_texts=["La limpieza dental cuesta $40.00 y dura 45 minutos."],
            )
        ]
    )

    assert verdicts[0].supported is True


def test_deterministic_answer_judge() -> None:
    judge = DeterministicJudge()

    verdict = judge.judge_answer(
        "¿Cuánto cuesta?", "Cuesta $40.00 y dura 45 minutos.", ["$40.00", "45 minutos"], []
    )

    assert verdict.correct is True
    assert verdict.completeness == 1.0


def test_llm_judge_maps_sentence_verdicts() -> None:
    chat = StubChat(
        {
            "verdicts": [
                GroundednessVerdictOut(index=0, supported=True, reason="ok").model_dump(),
                GroundednessVerdictOut(index=1, supported=False, reason="no").model_dump(),
            ]
        }
    )
    judge = LlmJudge(chat)
    sentences = [
        JudgedSentence(index=0, text="uno", cited_texts=["a"]),
        JudgedSentence(index=1, text="dos", cited_texts=["b"]),
    ]

    verdicts = judge.judge_groundedness(sentences)

    assert [verdict.supported for verdict in verdicts] == [True, False]
    assert verdicts[1].reason == "no"
    assert chat.requests[0].task is LlmTask.JUDGE_GROUNDEDNESS


def test_llm_judge_answer_uses_judge_answer_task() -> None:
    chat = StubChat({"correct": True, "completeness": 0.75, "reason": "ok"})
    judge = LlmJudge(chat)

    verdict = judge.judge_answer("q", "a", ["k"], [])

    assert verdict == AnswerVerdict(correct=True, completeness=0.75, reason="ok")
    assert chat.requests[0].task is LlmTask.JUDGE_ANSWER


def test_llm_judge_missing_verdict_is_unsupported() -> None:
    chat = StubChat({"verdicts": []})
    judge = LlmJudge(chat)

    verdicts = judge.judge_groundedness([JudgedSentence(index=3, text="x", cited_texts=["y"])])

    assert verdicts[0].supported is False
    assert verdicts[0].reason == "missing"


def test_llm_judge_schema_is_pinned() -> None:
    chat = StubChat({"verdicts": []})
    LlmJudge(chat).judge_groundedness([JudgedSentence(index=0, text="x", cited_texts=["y"])])
    assert chat.requests[0].schema is JudgeGroundednessOut
    assert chat.requests[0].user_json["sentences"][0]["index"] == 0


def test_judge_requests_are_sequences() -> None:
    sentences: Sequence[JudgedSentence] = []
    assert DeterministicJudge().judge_groundedness(sentences) == []
