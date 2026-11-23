"""Judge adapters for groundedness and answer quality (S37, D26, D27).

``DeterministicJudge`` is the CI judge: lexical coverage of the cited text plus
an exact numeric check. ``LlmJudge`` wraps any ``ChatModelPort`` with the
structured ``judge_groundedness`` / ``judge_answer`` tasks and can only remove
support, never grant it (the graph ANDs its verdict with the deterministic
validator).
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from clinic_rag.application.graph import prompts
from clinic_rag.application.graph.schemas import JudgeAnswerOut, JudgeGroundednessOut
from clinic_rag.application.ports import (
    AnswerVerdict,
    ChatModelPort,
    JsonRequest,
    JudgedSentence,
    LlmTask,
)
from clinic_rag.domain.models import SentenceVerdict
from clinic_rag.domain.text import analyze, fold

DETERMINISTIC_COVERAGE = 0.8
"""Minimum analyzed-token coverage for a deterministic "supported" verdict."""

_NUMBER = re.compile(r"\$?\d+(?:[.,:]\d+)*%?")
_CITATION = re.compile(r"\[\s*\d+(?:\s*,\s*\d+)*\s*\]")


def digits(text: str) -> set[str]:
    """Return every numeric token of ``text`` in the D16 digits-only form."""
    numbers: set[str] = set()
    for match in _NUMBER.findall(text):
        digits_only = re.sub(r"\D", "", match)
        if digits_only:
            numbers.add(digits_only.lstrip("0") or "0")
    return numbers


def coverage(sentence: str, cited_text: str) -> float:
    """Return the fraction of the sentence's analyzed tokens present in the citations."""
    sentence_tokens = set(analyze(sentence))
    if not sentence_tokens:
        return 1.0
    cited_tokens = set(analyze(cited_text))
    return len(sentence_tokens & cited_tokens) / len(sentence_tokens)


class DeterministicJudge:
    """Deterministic groundedness and key-fact judge used by CI and the doc gate."""

    name = "deterministic"

    def __init__(self, *, threshold: float = DETERMINISTIC_COVERAGE) -> None:
        self.threshold = threshold

    def judge_groundedness(
        self,
        sentences: Sequence[JudgedSentence],
    ) -> list[SentenceVerdict]:
        """Return one lexical verdict per sentence."""
        verdicts: list[SentenceVerdict] = []
        for sentence in sentences:
            cited = " ".join(sentence.cited_texts)
            text = _CITATION.sub(" ", sentence.text)
            supported = coverage(text, cited) >= self.threshold and (digits(text) <= digits(cited))
            verdicts.append(
                SentenceVerdict(
                    index=sentence.index,
                    supported=supported,
                    reason="" if supported else "deterministic_coverage",
                )
            )
        return verdicts

    def judge_answer(
        self,
        question: str,
        answer: str,
        key_facts: Sequence[str],
        context: Sequence[str],
    ) -> AnswerVerdict:
        """Return key-fact coverage for the whole answer."""
        del question, context
        answer_folded = fold(answer)
        present = [fact for fact in key_facts if fold(fact) in answer_folded]
        completeness = len(present) / len(key_facts) if key_facts else 0.0
        return AnswerVerdict(
            correct=bool(key_facts) and len(present) == len(key_facts),
            completeness=completeness,
            reason="key_fact_coverage",
        )


class LlmJudge:
    """Judge backed by a structured chat model (T20 uses a real model)."""

    name = "llm"

    def __init__(self, chat: ChatModelPort) -> None:
        self._chat = chat

    def judge_groundedness(
        self,
        sentences: Sequence[JudgedSentence],
    ) -> list[SentenceVerdict]:
        """Ask the model for sentence verdicts."""
        request: JsonRequest[JudgeGroundednessOut] = JsonRequest(
            task=LlmTask.JUDGE_GROUNDEDNESS,
            system=prompts.system_prompt(LlmTask.JUDGE_GROUNDEDNESS),
            user_json=prompts.build_judge_groundedness_payload(
                [
                    {
                        "index": sentence.index,
                        "text": sentence.text,
                        "cited_texts": sentence.cited_texts,
                    }
                    for sentence in sentences
                ]
            ),
            schema=JudgeGroundednessOut,
        )
        result = self._chat.complete_json(request)
        by_index = {verdict.index: verdict for verdict in result.value.verdicts}
        return [
            SentenceVerdict(
                index=sentence.index,
                supported=bool(by_index[sentence.index].supported)
                if sentence.index in by_index
                else False,
                reason=by_index[sentence.index].reason if sentence.index in by_index else "missing",
            )
            for sentence in sentences
        ]

    def judge_answer(
        self,
        question: str,
        answer: str,
        key_facts: Sequence[str],
        context: Sequence[str],
    ) -> AnswerVerdict:
        """Ask the model whether the answer covers the expected key facts."""
        request: JsonRequest[JudgeAnswerOut] = JsonRequest(
            task=LlmTask.JUDGE_ANSWER,
            system=prompts.system_prompt(LlmTask.JUDGE_ANSWER),
            user_json={
                "question": question,
                "answer": answer,
                "key_facts": list(key_facts),
                "context": list(context),
            },
            schema=JudgeAnswerOut,
        )
        result = self._chat.complete_json(request)
        return AnswerVerdict(
            correct=result.value.correct,
            completeness=result.value.completeness,
            reason=result.value.reason,
        )


__all__ = [
    "DETERMINISTIC_COVERAGE",
    "DeterministicJudge",
    "LlmJudge",
    "coverage",
    "digits",
]
