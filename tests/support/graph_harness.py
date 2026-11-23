"""Build a compiled agent graph over the seeded fake-embedding index (T9 tests)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from clinic_rag.adapters.llm.scripted import ScriptedChatModel
from clinic_rag.adapters.storage.repositories import SqlConversationStore
from clinic_rag.application.graph.deps import GraphDeps, GraphSettings
from clinic_rag.application.graph.runner import RagRunner
from clinic_rag.application.ports import JsonRequest
from clinic_rag.application.services.retrieval import RetrievalResult
from clinic_rag.domain.citations import split_sentences
from clinic_rag.domain.leak import LeakDetector
from clinic_rag.domain.models import JudgeKind, RetrievalMode, Role
from support.harness import RetrievalHarness, build_retrieval_harness


class SequentialIds:
    """Deterministic run ids for byte-stable assertions."""

    def __init__(self) -> None:
        self.value = 0

    def new_run_id(self) -> str:
        self.value += 1
        return f"run_{self.value:04d}"


class SpyRetrieval:
    """Delegate retrieval while recording every query the graph issues."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.queries: list[str] = []

    def search(self, query: str, **kwargs: Any) -> RetrievalResult:
        self.queries.append(query)
        return self.inner.search(query, **kwargs)

    def internal_fingerprints(self) -> LeakDetector:
        return self.inner.internal_fingerprints()


class BrokenRetrieval:
    """Deliberately leaks one internal chunk to prove the node neutralises it."""

    def __init__(self, chunk: Any) -> None:
        self.chunk = chunk

    def search(self, query: str, **kwargs: Any) -> RetrievalResult:
        del kwargs
        return RetrievalResult(
            query=query,
            role=Role.PATIENT,
            mode=RetrievalMode.HYBRID,
            items=[self.chunk],
        )

    def internal_fingerprints(self) -> LeakDetector:
        return LeakDetector.from_chunks([self.chunk.text], [])


@dataclass
class GraphHarness:
    retrieval: RetrievalHarness
    deps: GraphDeps
    runner: RagRunner
    chat: ScriptedChatModel
    spy: SpyRetrieval
    conversations: SqlConversationStore


def build_graph_harness(  # noqa: PLR0913 - explicit test wiring
    home: Any,
    chat: ScriptedChatModel,
    *,
    retrieval: Any = None,
    runner_retrieval: Any = None,
    retrieval_harness: RetrievalHarness | None = None,
    judges: Mapping[JudgeKind, Any] | None = None,
) -> GraphHarness:
    """Ingest the bundled KB and compile the graph around a scripted chat model."""
    retrieval_harness = retrieval_harness or build_retrieval_harness(home)
    inner = runner_retrieval or retrieval or retrieval_harness.service
    spy = SpyRetrieval(inner)
    conversations = SqlConversationStore(retrieval_harness.engine, clock=retrieval_harness.clock)
    deps = GraphDeps(
        chat=chat,
        retrieval=spy,
        audit=retrieval_harness.audit,
        clock=retrieval_harness.clock,
        ids=SequentialIds(),
        # Scripted scenarios assert a fixed candidate order; pin the retrieval
        # mode to hybrid so they test graph mechanics independently of the
        # product default (vector since T20).
        settings=replace(
            GraphSettings.from_settings(retrieval_harness.settings),
            mode=RetrievalMode.HYBRID,
        ),
        judges=dict(judges or {}),
        conversations=conversations,
        models={"chat": chat.name},
    )
    runner = RagRunner(deps)
    return GraphHarness(
        retrieval=retrieval_harness,
        deps=deps,
        runner=runner,
        chat=chat,
        spy=spy,
        conversations=conversations,
    )


# ------------------------------------------------------------------ script steps
def classify_in_domain(request: JsonRequest[Any]) -> dict[str, Any]:
    del request
    return {
        "domain": "in_domain",
        "medical_advice": False,
        "emergency": False,
        "needs_decomposition": False,
    }


def rewrite(*queries: str, standalone: str = "consulta independiente") -> Any:
    def step(request: JsonRequest[Any]) -> dict[str, Any]:
        del request
        return {"standalone_query": standalone, "sub_queries": list(queries)}

    return step


def requery(*queries: str) -> Any:
    def step(request: JsonRequest[Any]) -> dict[str, Any]:
        del request
        return {"queries": list(queries)}

    return step


def grade_all(*, relevant: bool) -> Any:
    def step(request: JsonRequest[Any]) -> dict[str, Any]:
        return {
            "grades": [
                {"chunk_id": chunk["chunk_id"], "relevant": relevant}
                for chunk in request.user_json.get("chunks", [])
            ]
        }

    return step


def first_sentence(text: str) -> str:
    """Return the first sentence with enough words for the citation validator."""
    for sentence in split_sentences(text):
        if len(sentence.split()) >= 4:
            return sentence.strip()
    return text.strip()


def answer_from_context(request: JsonRequest[Any]) -> dict[str, Any]:
    """Build a grounded answer from the numbered context (test generator)."""
    context = request.user_json.get("context", [])
    if not context:
        return {"answer": "No tengo información suficiente para responder."}
    parts = [f"{first_sentence(item['text'])} [{item['n']}]" for item in context[:2]]
    return {"answer": " ".join(parts)}


def answer_wrong_number(request: JsonRequest[Any]) -> dict[str, Any]:
    context = request.user_json.get("context", [])
    number = context[0]["n"] if context else 1
    return {"answer": f"La limpieza dental cuesta $999.00 [{number}]."}


def answer_with_feedback(request: JsonRequest[Any]) -> dict[str, Any]:
    """Regenerate correctly only when repair feedback is present."""
    if not request.user_json.get("feedback"):
        return answer_wrong_number(request)
    return answer_from_context(request)


__all__ = [
    "BrokenRetrieval",
    "GraphHarness",
    "SequentialIds",
    "SpyRetrieval",
    "answer_from_context",
    "answer_with_feedback",
    "answer_wrong_number",
    "build_graph_harness",
    "classify_in_domain",
    "first_sentence",
    "grade_all",
    "requery",
    "rewrite",
]
