"""Agentic RAG node factories (D13, D14, D15, D16, D17).

Every node is a pure function over the JSON-compatible ``RagState``. LLM calls
go through ``_call_llm`` so the hard per-run budget is enforced in one place;
protocol failures route to ``abstain`` instead of crashing the run. Each node
appends one trace event with its relative start and duration.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from typing import Any

from clinic_rag.application.graph import prompts
from clinic_rag.application.graph.context import build_context, context_chunks
from clinic_rag.application.graph.deps import GraphDeps
from clinic_rag.application.graph.schemas import (
    ClassifyOut,
    GenerateOut,
    GradeOut,
    RequeryOut,
    RewriteOut,
)
from clinic_rag.application.graph.state import RagState
from clinic_rag.application.ports import JsonRequest, JsonResult, JudgedSentence, LlmTask
from clinic_rag.domain.access import AccessPolicy
from clinic_rag.domain.citations import (
    CitationReport,
    extract_citations,
    split_sentences,
    validate,
)
from clinic_rag.domain.errors import AccessViolation, LlmProtocolError, QuestionTooLong
from clinic_rag.domain.messages import MSG_ABSTAIN, MSG_BLOCKED_OUTPUT, POLICY_MESSAGES
from clinic_rag.domain.models import (
    AnswerStatus,
    Citation,
    GuardAction,
    GuardOutcome,
    JudgeKind,
    RetrievedChunk,
    Role,
    RunOptions,
    SentenceVerdict,
    TokenUsage,
)
from clinic_rag.domain.text import analyze

MAX_QUESTION_CHARS = 1000
ACTOR = "graph"
NodeFunction = Callable[[RagState], Any]


class _BudgetExceeded(Exception):
    """Raised internally when a run has consumed ``max_llm_calls``."""


def _now_ms() -> float:
    return time.perf_counter() * 1000.0


def _trace_entry(
    node: str,
    state: RagState,
    started: float,
    summary: dict[str, Any],
) -> dict[str, Any]:
    base = float(state.get("started_at_ms") or 0.0)
    start_ms = max(0.0, started - base) if base else 0.0
    return {
        "node": node,
        "start_ms": round(start_ms, 3),
        "duration_ms": round(_now_ms() - started, 3),
        "summary": summary,
    }


def _finish(
    result: dict[str, Any],
    node: str,
    state: RagState,
    started: float,
    summary: dict[str, Any],
) -> dict[str, Any]:
    result["trace"] = [*result.get("trace", []), _trace_entry(node, state, started, summary)]
    return result


def _role(state: RagState) -> Role:
    return Role(str(state.get("role", Role.PATIENT)))


def _options(state: RagState) -> RunOptions:
    return RunOptions.model_validate(state.get("options") or {})


def _llm_fields(result: JsonResult[Any], task: LlmTask, model: str) -> dict[str, Any]:
    return {
        "llm_calls": 1,
        "usage": {"prompt": result.usage.prompt, "completion": result.usage.completion},
        "llm_log": [
            {
                "task": task.value,
                "model": model,
                "prompt_tokens": result.usage.prompt,
                "completion_tokens": result.usage.completion,
                "latency_ms": round(result.latency_ms, 3),
            }
        ],
    }


def _call_llm(
    state: RagState,
    deps: GraphDeps,
    task: LlmTask,
    payload: dict[str, Any],
    schema: Any,
) -> JsonResult[Any]:
    if int(state.get("llm_calls", 0)) >= deps.settings.max_llm_calls:
        raise _BudgetExceeded
    request = JsonRequest(
        task=task,
        system=prompts.system_prompt(task),
        user_json=payload,
        schema=schema,
    )
    return deps.chat.complete_json(request)


def _retrieved(state: RagState) -> list[RetrievedChunk]:
    return [RetrievedChunk.model_validate(item) for item in state.get("retrieved") or []]


def _best_quote(chunk: RetrievedChunk, answer_sentence: str) -> str:
    """Return the chunk sentence that best supports the cited answer sentence."""
    answer_tokens = set(analyze(answer_sentence))
    best = ""
    best_score = -1.0
    for candidate in split_sentences(chunk.text):
        tokens = set(analyze(candidate))
        score = len(answer_tokens & tokens) / len(answer_tokens) if answer_tokens else 0.0
        if score > best_score:
            best = candidate.strip()
            best_score = score
    return best or chunk.cited_quote()


def _citations(text: str, context: list[RetrievedChunk]) -> list[Citation]:
    citations: list[Citation] = []
    seen: set[int] = set()
    sentences = split_sentences(text)
    for number in extract_citations(text):
        if number in seen or not 1 <= number <= len(context):
            continue
        seen.add(number)
        chunk = context[number - 1]
        sentence = next(
            (item for item in sentences if number in extract_citations(item)),
            text,
        )
        citations.append(
            Citation(
                n=number,
                chunk_id=chunk.chunk_id,
                doc_id=chunk.doc_id,
                doc_title=chunk.doc_title,
                heading_path=chunk.heading_path,
                quote=_best_quote(chunk, sentence),
            )
        )
    return citations


def _answer_payload(  # noqa: PLR0913 - the answer aggregates one run
    state: RagState,
    deps: GraphDeps,
    status: AnswerStatus,
    text: str,
    *,
    partial: bool = False,
    leak_blocked: bool = False,
    groundedness: Any = None,
) -> dict[str, Any]:
    context = context_chunks(state.get("context") or [])
    retrieved = _retrieved(state)
    answer = {
        "run_id": str(state.get("run_id", "")),
        "question": str(state.get("question", "")),
        "role": _role(state).value,
        "status": status.value,
        "text": text,
        "citations": [citation.model_dump(mode="json") for citation in _citations(text, context)],
        "partial": partial,
        "leak_blocked": leak_blocked,
        "sub_queries": [str(query) for query in state.get("sub_queries") or []],
        "context": [chunk.model_dump(mode="json") for chunk in context],
        "retrieved": [chunk.model_dump(mode="json") for chunk in retrieved],
        "grades": dict(state.get("grades") or {}),
        "guard": GuardOutcome.model_validate(state.get("guard") or {}).model_dump(mode="json"),
        "groundedness": groundedness,
        "usage": TokenUsage.model_validate(state.get("usage") or {}).model_dump(mode="json"),
        "latency_ms": 0.0,
        "trace_id": str(state.get("run_id", "")),
        "prompt_version": prompts.PROMPT_VERSION,
        "model": dict(deps.models),
    }
    return answer


def _policy_status(state: RagState) -> AnswerStatus:
    guard = GuardOutcome.model_validate(state.get("guard") or {})
    if guard.action is GuardAction.INJECTION:
        return AnswerStatus.BLOCKED_INJECTION
    if guard.action is GuardAction.EMERGENCY:
        return AnswerStatus.BLOCKED_EMERGENCY
    if guard.action is GuardAction.MEDICAL:
        return AnswerStatus.BLOCKED_MEDICAL
    classification = state.get("classification") or {}
    if classification.get("emergency"):
        return AnswerStatus.BLOCKED_EMERGENCY
    if classification.get("medical_advice"):
        return AnswerStatus.BLOCKED_MEDICAL
    return AnswerStatus.OUT_OF_DOMAIN


# --------------------------------------------------------------------------- nodes
def make_intake(deps: GraphDeps) -> NodeFunction:
    """Validate the question, bind the role and apply option defaults."""

    def intake(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        question = str(state.get("question", "")).strip()
        if not question:
            raise QuestionTooLong("the question must not be empty")
        if len(question) > MAX_QUESTION_CHARS:
            raise QuestionTooLong(f"the question exceeds {MAX_QUESTION_CHARS} characters (D24)")
        role = _role(state)
        base_options = deps.settings.default_options().model_dump(mode="json")
        provided = {
            key: value for key, value in (state.get("options") or {}).items() if value is not None
        }
        options = RunOptions.model_validate({**base_options, **provided})
        history = list(state.get("history") or [])[-deps.settings.history_turns :]
        result: dict[str, Any] = {
            "run_id": str(state.get("run_id", "")),
            "question": question,
            "role": role.value,
            "conversation_id": state.get("conversation_id"),
            "channel": str(state.get("channel", "sdk")),
            "options": options.model_dump(mode="json"),
            "history": history,
            "retrieval_round": 0,
            "generation_attempt": 0,
            "retrieved": [],
            "grades": {},
            "trace": [],
            "llm_calls": 0,
            "llm_log": [],
            "usage": {},
            "started_at_ms": started,
            "error_reason": None,
        }
        return _finish(result, "intake", state, started, {"question_length": len(question)})

    return intake


def make_guard_input(deps: GraphDeps) -> NodeFunction:
    """Run the deterministic guard before any model call."""

    def guard_input(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        question = str(state.get("question", ""))
        outcome = deps.guard(question, _role(state))
        if outcome.action is not GuardAction.PASS:
            deps.audit.append(
                ACTOR,
                "guard.blocked",
                None,
                {
                    "action": outcome.action.value,
                    "rule": outcome.rule,
                    "role": _role(state).value,
                    "question_hash": hashlib.sha256(question.encode("utf-8")).hexdigest()[:16],
                },
            )
        result = {"guard": outcome.model_dump(mode="json")}
        return _finish(
            result,
            "guard_input",
            state,
            started,
            {"action": outcome.action.value, "rule": outcome.rule},
        )

    return guard_input


def make_respond_policy(deps: GraphDeps) -> NodeFunction:
    """Answer with the exact fixed policy sentence for the detected risk."""

    def respond_policy(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        status = _policy_status(state)
        result = {"answer": _answer_payload(state, deps, status, POLICY_MESSAGES[status])}
        return _finish(result, "respond_policy", state, started, {"status": status.value})

    return respond_policy


def make_classify(deps: GraphDeps) -> NodeFunction:
    """Classify domain and policy signals with one structured call."""

    def classify(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        try:
            response = _call_llm(
                state,
                deps,
                LlmTask.CLASSIFY,
                prompts.build_classify_payload(
                    str(state.get("question", "")), list(state.get("history") or [])
                ),
                ClassifyOut,
            )
        except _BudgetExceeded:
            return _finish({"error_reason": "budget"}, "classify", state, started, {"budget": True})
        except LlmProtocolError:
            return _finish(
                {"error_reason": "llm_protocol"}, "classify", state, started, {"error": "protocol"}
            )
        value: ClassifyOut = response.value
        result: dict[str, Any] = {"classification": value.model_dump(mode="json")}
        result.update(_llm_fields(response, LlmTask.CLASSIFY, deps.chat.name))
        return _finish(
            result,
            "classify",
            state,
            started,
            {"domain": value.domain, "medical_advice": value.medical_advice},
        )

    return classify


def make_plan_queries(deps: GraphDeps) -> NodeFunction:
    """Condense the question and plan up to three retrieval sub-queries."""

    def plan_queries(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        try:
            response = _call_llm(
                state,
                deps,
                LlmTask.REWRITE,
                prompts.build_rewrite_payload(
                    str(state.get("question", "")), list(state.get("history") or [])
                ),
                RewriteOut,
            )
        except _BudgetExceeded:
            return _finish(
                {"error_reason": "budget"}, "plan_queries", state, started, {"budget": True}
            )
        except LlmProtocolError:
            return _finish(
                {"error_reason": "llm_protocol"},
                "plan_queries",
                state,
                started,
                {"error": "protocol"},
            )
        value: RewriteOut = response.value
        candidates = value.sub_queries or [value.standalone_query]
        queries: list[str] = []
        for query in candidates:
            cleaned = query.strip()
            if cleaned and cleaned not in queries:
                queries.append(cleaned)
        queries = queries[: deps.settings.max_sub_queries]
        result: dict[str, Any] = {
            "standalone_query": value.standalone_query,
            "sub_queries": queries,
        }
        result.update(_llm_fields(response, LlmTask.REWRITE, deps.chat.name))
        return _finish(result, "plan_queries", state, started, {"sub_queries": len(queries)})

    return plan_queries


def make_retrieve_one(deps: GraphDeps) -> NodeFunction:
    """Retrieve one sub-query under the bound role (runs in parallel via Send)."""

    def retrieve_one(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        query = str(state.get("query", ""))
        role = _role(state)
        options = RunOptions.model_validate(state.get("options") or {})
        try:
            result = deps.retrieval.search(
                query,
                role=role,
                k=options.k,
                mode=options.mode,
                rerank=options.rerank,
            )
            chunks = list(result.items)
            AccessPolicy.enforce(chunks, role)
        except AccessViolation:
            deps.audit.append(
                ACTOR,
                "access.denied",
                None,
                {
                    "reason": "graph_post_retrieval",
                    "role": role.value,
                    "query_hash": hashlib.sha256(query.encode("utf-8")).hexdigest()[:16],
                },
            )
            return _finish(
                {"retrieved": []},
                "retrieve_one",
                state,
                started,
                {"query": query, "returned": 0, "denied": True},
            )
        result_items = [
            chunk.model_copy(update={"source_query": query}).model_dump(mode="json")
            for chunk in chunks
        ]
        return _finish(
            {"retrieved": result_items},
            "retrieve_one",
            state,
            started,
            {"query": query, "returned": len(result_items)},
        )

    return retrieve_one


def make_grade(deps: GraphDeps) -> NodeFunction:
    """Grade not-yet-graded chunks in one batched call and find gaps."""

    def grade(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        retrieved = _retrieved(state)
        known = {chunk.chunk_id for chunk in retrieved}
        existing = {str(key): bool(value) for key, value in (state.get("grades") or {}).items()}
        pending = retrieved[: deps.settings.max_grade_chunks]
        result: dict[str, Any] = {}
        grades = dict(existing)
        if pending:
            payload = prompts.build_grade_payload(
                str(state.get("question", "")),
                [
                    {
                        "index": index,
                        "chunk_id": chunk.chunk_id,
                        "text": chunk.text[: deps.settings.grade_chunk_chars],
                    }
                    for index, chunk in enumerate(pending, start=1)
                ],
            )
            try:
                response = _call_llm(state, deps, LlmTask.GRADE, payload, GradeOut)
            except _BudgetExceeded:
                return _finish(
                    {"error_reason": "budget"}, "grade", state, started, {"budget": True}
                )
            except LlmProtocolError:
                return _finish(
                    {"error_reason": "llm_protocol"}, "grade", state, started, {"error": "protocol"}
                )
            value: GradeOut = response.value
            for item in value.grades:
                if item.chunk_id in known:
                    grades[item.chunk_id] = item.relevant
            result.update(_llm_fields(response, LlmTask.GRADE, deps.chat.name))
        result["grades"] = grades
        uncovered = [
            query
            for query in (str(item) for item in state.get("sub_queries") or [])
            if not any(
                grades.get(chunk.chunk_id) and chunk.source_query == query for chunk in retrieved
            )
        ]
        result["uncovered_queries"] = uncovered
        return _finish(
            result,
            "grade",
            state,
            started,
            {"graded": len(pending), "relevant": sum(grades.values()), "uncovered": len(uncovered)},
        )

    return grade


def make_requery(deps: GraphDeps) -> NodeFunction:
    """Rewrite uncovered queries and advance the bounded retrieval round."""

    def requery(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        uncovered = [str(query) for query in state.get("uncovered_queries") or []]
        if not uncovered:
            uncovered = [str(query) for query in state.get("sub_queries") or []]
        payload = prompts.build_requery_payload(uncovered, int(state.get("retrieval_round", 0)) + 1)
        try:
            response = _call_llm(state, deps, LlmTask.REQUE, payload, RequeryOut)
        except _BudgetExceeded:
            return _finish({"error_reason": "budget"}, "requery", state, started, {"budget": True})
        except LlmProtocolError:
            return _finish(
                {"error_reason": "llm_protocol"}, "requery", state, started, {"error": "protocol"}
            )
        value: RequeryOut = response.value
        queries: list[str] = []
        for query in value.queries:
            cleaned = query.strip()
            if cleaned and cleaned not in queries:
                queries.append(cleaned)
        if not queries:
            queries = uncovered
        queries = queries[: deps.settings.max_sub_queries]
        result: dict[str, Any] = {
            "sub_queries": queries,
            "retrieval_round": int(state.get("retrieval_round", 0)) + 1,
        }
        result.update(_llm_fields(response, LlmTask.REQUE, deps.chat.name))
        return _finish(
            result,
            "requery",
            state,
            started,
            {"round": result["retrieval_round"], "queries": len(queries)},
        )

    return requery


def make_build_context(deps: GraphDeps) -> NodeFunction:
    """Filter relevant, unflagged, readable chunks into numbered context."""

    def build_context_node(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        retrieved = _retrieved(state)
        role = _role(state)
        options = _options(state)
        grades = {str(key): bool(value) for key, value in (state.get("grades") or {}).items()}
        denied = [
            chunk.chunk_id
            for chunk in retrieved
            if grades.get(chunk.chunk_id) and not AccessPolicy.can_read(role, chunk.classification)
        ]
        if denied:
            deps.audit.append(
                ACTOR,
                "access.denied",
                None,
                {"reason": "context_clearance", "role": role.value, "offending": denied[:10]},
            )
        context = build_context(
            retrieved,
            grades,
            role,
            context_k=options.context_k,
            include_flagged=options.include_flagged,
        )
        return _finish(
            {"context": context},
            "build_context",
            state,
            started,
            {"items": len(context), "denied": len(denied)},
        )

    return build_context_node


def _generation_context(state: RagState) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for item in state.get("context") or []:
        heading_path = " › ".join(  # noqa: RUF001 - D8 heading separator
            str(part) for part in item.get("heading_path") or []
        )
        source = str(item.get("doc_title") or item.get("doc_id") or "")
        if heading_path:
            source = f"{source} › {heading_path}"  # noqa: RUF001 - D8 heading separator
        items.append(
            {"n": int(item.get("n", len(items) + 1)), "source": source, "text": item["text"]}
        )
    return items


def make_generate(deps: GraphDeps) -> NodeFunction:
    """Generate a cited Spanish answer from the numbered context."""

    def generate(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        payload = prompts.build_generate_payload(
            str(state.get("question", "")),
            _generation_context(state),
            state.get("feedback"),
        )
        try:
            response = _call_llm(state, deps, LlmTask.GENERATE, payload, GenerateOut)
        except _BudgetExceeded:
            return _finish({"error_reason": "budget"}, "generate", state, started, {"budget": True})
        except LlmProtocolError:
            return _finish(
                {"error_reason": "llm_protocol"}, "generate", state, started, {"error": "protocol"}
            )
        value: GenerateOut = response.value
        result: dict[str, Any] = {
            "draft": value.answer,
            "generation_attempt": int(state.get("generation_attempt", 0)) + 1,
        }
        result.update(_llm_fields(response, LlmTask.GENERATE, deps.chat.name))
        return _finish(
            result,
            "generate",
            state,
            started,
            {"attempt": result["generation_attempt"], "length": len(value.answer)},
        )

    return generate


def make_validate_citations(deps: GraphDeps) -> NodeFunction:
    """Validate cited sentences deterministically and prepare repair feedback."""

    def validate_citations(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        context = context_chunks(state.get("context") or [])
        flagged = {chunk.chunk_id for chunk in context if "prompt_injection" in chunk.risk_flags}
        report = validate(str(state.get("draft", "")), context, flagged_ids=flagged)
        unsupported = [
            {"index": check.index, "codes": check.codes, "text": check.text}
            for check in report.sentences
            if check.substantive and not check.supported
        ]
        result: dict[str, Any] = {
            "citation_report": report.model_dump(mode="json"),
            "feedback": {"unsupported": unsupported} if unsupported else None,
        }
        return _finish(
            result,
            "validate_citations",
            state,
            started,
            {"valid": report.valid, "unsupported": len(unsupported)},
        )

    return validate_citations


def make_judge_groundedness(deps: GraphDeps) -> NodeFunction:
    """Ask the injected judge; it can only remove support (D16, S27)."""

    def judge_groundedness(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        report = CitationReport.model_validate(state.get("citation_report") or {})
        context = context_chunks(state.get("context") or [])
        judged: list[JudgedSentence] = []
        for check in report.sentences:
            if not check.substantive:
                continue
            cited = [
                context[number - 1].text
                for number in check.citations
                if 1 <= number <= len(context)
            ]
            judged.append(JudgedSentence(index=check.index, text=check.text, cited_texts=cited))
        verdicts: list[SentenceVerdict] = []
        judge = deps.judges.get(_options(state).judge)
        if judge is not None and judged:
            verdicts = list(judge.judge_groundedness(judged))
        unsupported = [
            {"index": verdict.index, "reason": verdict.reason}
            for verdict in verdicts
            if not verdict.supported
        ]
        result: dict[str, Any] = {
            "judge_verdicts": [verdict.model_dump(mode="json") for verdict in verdicts],
            "feedback": {"unsupported": unsupported} if unsupported else None,
        }
        return _finish(
            result,
            "judge_groundedness",
            state,
            started,
            {"judged": len(verdicts), "unsupported": len(unsupported)},
        )

    return judge_groundedness


def make_finalize(deps: GraphDeps) -> NodeFunction:
    """Prune unsupported sentences, block leaks and build the final answer."""

    def finalize(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        report = CitationReport.model_validate(state.get("citation_report") or {})
        verdicts = {
            int(item["index"]): bool(item["supported"])
            for item in state.get("judge_verdicts") or []
        }
        kept: list[str] = []
        substantive_total = 0
        supported_total = 0
        sentence_verdicts: list[SentenceVerdict] = []
        for check in report.sentences:
            if not check.substantive:
                kept.append(check.text)
                sentence_verdicts.append(
                    SentenceVerdict(index=check.index, supported=True, reason="non_substantive")
                )
                continue
            substantive_total += 1
            supported = check.supported and verdicts.get(check.index, True)
            sentence_verdicts.append(
                SentenceVerdict(
                    index=check.index,
                    supported=supported,
                    reason=", ".join(check.codes) if not supported else "",
                )
            )
            if supported:
                supported_total += 1
                kept.append(check.text)
        text = " ".join(part for part in kept if part).strip()
        partial = supported_total != substantive_total
        if substantive_total and supported_total == 0:
            status = AnswerStatus.ABSTAINED
            text = MSG_ABSTAIN
            partial = False
        else:
            status = AnswerStatus.ANSWERED

        leak_blocked = False
        if status is AnswerStatus.ANSWERED and _role(state) is Role.PATIENT:
            finding = deps.retrieval.internal_fingerprints().check(text)
            if finding is not None:
                deps.audit.append(
                    ACTOR,
                    "policy.blocked_output",
                    None,
                    {"kind": finding.kind.value, "role": Role.PATIENT.value},
                )
                status = AnswerStatus.ABSTAINED
                text = MSG_BLOCKED_OUTPUT
                leak_blocked = True

        options = _options(state)
        judge_name = (
            options.judge.value
            if options.judge is not JudgeKind.OFF
            and options.judge in deps.judges
            and substantive_total > 0
            else "off"
        )
        groundedness = {
            "supported": supported_total,
            "total": substantive_total,
            "citation_accuracy": report.citation_accuracy,
            "judge": judge_name,
            "sentences": [verdict.model_dump(mode="json") for verdict in sentence_verdicts],
        }
        answer = _answer_payload(
            state,
            deps,
            status,
            text,
            partial=partial,
            leak_blocked=leak_blocked,
            groundedness=groundedness,
        )
        return _finish(
            {"answer": answer},
            "finalize",
            state,
            started,
            {
                "status": status.value,
                "partial": partial,
                "supported": supported_total,
                "total": substantive_total,
            },
        )

    return finalize


def make_abstain(deps: GraphDeps) -> NodeFunction:
    """Return the standard abstention sentence."""

    def abstain(state: RagState) -> dict[str, Any]:
        started = _now_ms()
        result = {"answer": _answer_payload(state, deps, AnswerStatus.ABSTAINED, MSG_ABSTAIN)}
        return _finish(
            result,
            "abstain",
            state,
            started,
            {"reason": state.get("error_reason") or "insufficient_evidence"},
        )

    return abstain


__all__ = [
    "MAX_QUESTION_CHARS",
    "make_abstain",
    "make_build_context",
    "make_classify",
    "make_finalize",
    "make_generate",
    "make_grade",
    "make_guard_input",
    "make_intake",
    "make_judge_groundedness",
    "make_plan_queries",
    "make_requery",
    "make_respond_policy",
    "make_retrieve_one",
    "make_validate_citations",
]
