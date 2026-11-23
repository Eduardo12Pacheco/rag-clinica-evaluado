"""Deterministic citation validation and pruning (D16, S26).

The generator must cite ``[n]`` markers bound to the context list. This module
checks, without an LLM, that every substantive sentence cites at least one valid
and non-flagged chunk, that the cited text lexically supports the sentence and
that every number in the sentence appears in a cited chunk.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence

from pydantic import Field

from clinic_rag.domain.messages import (
    DISCLAIMER,
    MSG_ABSTAIN,
    MSG_BLOCKED_OUTPUT,
    MSG_EMERGENCY,
    MSG_INJECTION,
    MSG_MEDICAL,
    MSG_OUT_OF_DOMAIN,
)
from clinic_rag.domain.models import (
    DomainModel,
    RetrievedChunk,
)
from clinic_rag.domain.text import analyze, sentences

_CITATION = re.compile(r"\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]")
_MARKER = re.compile(r"\[\d{1,2}(?:\s*,\s*\d{1,2})*\]")
_NUMBER = re.compile(r"\$?\d+(?:[.,:]\d+)*%?")
_WORD = re.compile(r"[^\W_]+")

#: A sentence needs at least this many word tokens to require a citation.
SUBSTANTIVE_MIN_WORDS = 4
#: Minimum analyzed-token coverage by the cited chunks (D16).
COVERAGE_THRESHOLD = 0.6

FIXED_MESSAGES: frozenset[str] = frozenset(
    {
        MSG_MEDICAL,
        MSG_EMERGENCY,
        MSG_INJECTION,
        MSG_OUT_OF_DOMAIN,
        MSG_ABSTAIN,
        MSG_BLOCKED_OUTPUT,
        DISCLAIMER,
    }
)


class SentenceCheck(DomainModel):
    """Validation result for one sentence of a generated answer."""

    index: int
    text: str
    citations: list[int] = Field(default_factory=list)
    substantive: bool = False
    supported: bool = False
    codes: list[str] = Field(default_factory=list)


class CitationReport(DomainModel):
    """Aggregate result of validating one generated answer."""

    sentences: list[SentenceCheck] = Field(default_factory=list)
    valid: bool = False
    citation_accuracy: float = 0.0


def split_sentences(text: str) -> list[str]:
    """Split an answer into sentences using the shared D16 splitter."""
    return sentences(text)


def extract_citations(text: str) -> list[int]:
    """Return every citation number in order, supporting ``[1][2]`` and ``[1, 2]``."""
    numbers: list[int] = []
    for group in _CITATION.findall(text):
        numbers.extend(int(part.strip()) for part in group.split(","))
    return numbers


def _is_substantive(sentence: str) -> bool:
    without_markers = _MARKER.sub(" ", sentence)
    return len(_WORD.findall(without_markers)) >= SUBSTANTIVE_MIN_WORDS


def _digits(text: str) -> set[str]:
    return {re.sub(r"\D", "", match) for match in _NUMBER.findall(text)}


def _is_flagged(chunk: RetrievedChunk, flagged_ids: Collection[str]) -> bool:
    return chunk.chunk_id in flagged_ids or "prompt_injection" in chunk.risk_flags


def _check_sentence(
    sentence: str,
    citations: Sequence[int],
    context: Sequence[RetrievedChunk],
    flagged_ids: Collection[str],
) -> list[str]:
    if not citations:
        return ["missing_citation"]
    codes: list[str] = []
    valid_numbers = [number for number in citations if 1 <= number <= len(context)]
    if len(valid_numbers) != len(citations):
        codes.append("invalid_citation")
    cited = [context[number - 1] for number in valid_numbers]
    if any(_is_flagged(chunk, flagged_ids) for chunk in cited):
        codes.append("flagged_source")
    if cited:
        without_markers = _MARKER.sub(" ", sentence)
        sentence_tokens = set(analyze(without_markers))
        cited_tokens = set(analyze(" ".join(chunk.text for chunk in cited)))
        coverage = (
            len(sentence_tokens & cited_tokens) / len(sentence_tokens) if sentence_tokens else 1.0
        )
        if coverage < COVERAGE_THRESHOLD:
            codes.append("unsupported")
        cited_numbers = _digits(" ".join(chunk.text for chunk in cited))
        if not _digits(without_markers) <= cited_numbers:
            codes.append("numeric_mismatch")
    return codes


def validate(
    answer_text: str,
    context: Sequence[RetrievedChunk],
    *,
    flagged_ids: Collection[str] | None = None,
) -> CitationReport:
    """Validate an answer against the chunks it is allowed to cite."""
    flagged = flagged_ids or frozenset()
    fixed_answer = answer_text.strip() in FIXED_MESSAGES
    checks: list[SentenceCheck] = []
    for index, sentence in enumerate(split_sentences(answer_text)):
        citations = extract_citations(sentence)
        substantive = not fixed_answer and _is_substantive(sentence)
        codes = _check_sentence(sentence, citations, context, flagged) if substantive else []
        checks.append(
            SentenceCheck(
                index=index,
                text=sentence,
                citations=citations,
                substantive=substantive,
                supported=substantive and not codes,
                codes=codes,
            )
        )
    substantive_checks = [check for check in checks if check.substantive]
    total_citations = sum(len(check.citations) for check in substantive_checks)
    supported_citations = sum(
        len(check.citations) for check in substantive_checks if check.supported
    )
    if total_citations:
        accuracy = supported_citations / total_citations
    else:
        accuracy = 1.0 if all(check.supported for check in substantive_checks) else 0.0
    valid = all(check.supported for check in substantive_checks)
    return CitationReport(sentences=checks, valid=valid, citation_accuracy=accuracy)


def prune(answer_text: str, report: CitationReport) -> str:
    """Return only the supported sentences of an answer, joined by a space."""
    del answer_text  # sentences already carry their exact text
    return " ".join(sentence.text for sentence in report.sentences if sentence.supported)
