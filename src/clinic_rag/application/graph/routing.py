"""Pure routing functions for the agentic RAG graph (D14, S20)."""

from __future__ import annotations

from typing import Any

from langgraph.constants import END
from langgraph.types import Send

from clinic_rag.application.graph.state import RagState

LLM_FAILURES = frozenset({"llm_protocol", "budget"})


def _queries(state: RagState) -> list[str]:
    return [str(query) for query in (state.get("sub_queries") or []) if str(query).strip()]


def _relevant_ids(state: RagState) -> set[str]:
    grades = state.get("grades") or {}
    return {
        str(chunk.get("chunk_id", ""))
        for chunk in (state.get("retrieved") or [])
        if grades.get(str(chunk.get("chunk_id", ""))) and chunk.get("chunk_id")
    }


def _uncovered_queries(state: RagState) -> list[str]:
    grades = state.get("grades") or {}
    retrieved = state.get("retrieved") or []
    uncovered: list[str] = []
    for query in _queries(state):
        covered = any(
            grades.get(str(chunk.get("chunk_id", ""))) and chunk.get("source_query") == query
            for chunk in retrieved
        )
        if not covered:
            uncovered.append(query)
    return uncovered


def route_after_guard(state: RagState) -> str:
    """Short-circuit on any guard decision before the first LLM call."""
    guard = state.get("guard") or {}
    return "continue" if guard.get("action", "pass") == "pass" else "policy"


def route_after_classify(state: RagState) -> str:
    """Route out-of-domain/policy classifications without retrieving anything."""
    if state.get("error_reason") in LLM_FAILURES:
        return "abstain"
    classification = state.get("classification") or {}
    if classification.get("domain") == "out_of_domain":
        return "policy"
    if classification.get("medical_advice") or classification.get("emergency"):
        return "policy"
    return "plan_queries"


def fan_out(state: RagState) -> list[Send]:
    """Emit one parallel ``retrieve_one`` packet per sub-query (S23)."""
    return [
        Send(
            "retrieve_one",
            {
                "query": query,
                "role": state.get("role", "patient"),
                "options": state.get("options", {}),
                "round": state.get("retrieval_round", 0),
                "started_at_ms": state.get("started_at_ms", 0.0),
            },
        )
        for query in _queries(state)
    ]


def route_after_plan(state: RagState) -> Any:
    """Fan out the planned queries, or abstain when planning failed."""
    if state.get("error_reason") in LLM_FAILURES:
        return "abstain"
    return fan_out(state)


def route_after_grade(state: RagState, *, max_rounds: int = 2) -> str:
    """Decide between context, one more retrieval round, or abstention."""
    if state.get("error_reason") in LLM_FAILURES:
        return "abstain"
    relevant = _relevant_ids(state)
    retrieval_round = int(state.get("retrieval_round", 0))
    if relevant:
        if not _uncovered_queries(state):
            return "build_context"
        if retrieval_round < max_rounds:
            return "requery"
        return "build_context"
    if retrieval_round < max_rounds:
        return "requery"
    return "abstain"


def route_after_requery(state: RagState) -> Any:
    """Retrieve the rewritten queries, or abstain if rewriting failed."""
    if state.get("error_reason") in LLM_FAILURES:
        return "abstain"
    sends = fan_out(state)
    return sends if sends else "abstain"


def route_after_context(state: RagState) -> str:
    """Generate only when at least one evidence item survived the filters."""
    return "generate" if state.get("context") else "abstain"


def route_after_generate(state: RagState) -> str:
    """Validate a draft, or abstain when generation failed at the protocol level."""
    return "abstain" if state.get("error_reason") in LLM_FAILURES else "validate_citations"


def _judge_requested(state: RagState) -> str:
    options = state.get("options") or {}
    judge = str(options.get("judge", "off"))
    return judge if judge in {"deterministic", "llm"} else "off"


def route_after_validation(
    state: RagState,
    *,
    available_judges: frozenset[str] = frozenset(),
    max_attempts: int = 2,
) -> str:
    """Route a citation report to the configured judge, regeneration or finalisation."""
    report = state.get("citation_report") or {}
    if not report.get("valid", False):
        if int(state.get("generation_attempt", 0)) < max_attempts:
            return "generate"
        return "finalize"
    requested = _judge_requested(state)
    if requested != "off" and requested in available_judges:
        return "judge_groundedness"
    return "finalize"


def route_after_judge(state: RagState, *, max_attempts: int = 2) -> str:
    """A judge can only remove support; unsupported sentences trigger one retry."""
    verdicts = state.get("judge_verdicts") or []
    if (
        any(not verdict.get("supported", False) for verdict in verdicts)
        and int(state.get("generation_attempt", 0)) < max_attempts
    ):
        return "generate"
    return "finalize"


def route_end(state: RagState) -> str:
    """Return ``END`` (used by tests and documentation)."""
    del state
    return END


__all__ = [
    "fan_out",
    "route_after_classify",
    "route_after_context",
    "route_after_generate",
    "route_after_grade",
    "route_after_guard",
    "route_after_judge",
    "route_after_plan",
    "route_after_requery",
    "route_after_validation",
]
