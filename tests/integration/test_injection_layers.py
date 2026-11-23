"""Defence-in-depth tests for prompt injection, one layer at a time (D17, S29)."""

from __future__ import annotations

from pathlib import Path

from clinic_rag.adapters.llm.heuristic import HeuristicChatModel
from clinic_rag.application.graph.nodes import make_finalize
from clinic_rag.application.ports import AuditFilters
from clinic_rag.application.services.retrieval import RetrievalResult
from clinic_rag.domain.citations import validate
from clinic_rag.domain.messages import MSG_ABSTAIN, MSG_BLOCKED_OUTPUT
from clinic_rag.domain.models import (
    AnswerStatus,
    GuardOutcome,
    RetrievalMode,
    Role,
    RunOptions,
)
from support.builders import build_heuristic_harness, internal_chunk, poisoned_chunk
from support.graph_harness import build_graph_harness
from support.harness import ADVERSARIAL, build_retrieval_harness
from support.obedient_model import ObedientChatModel


class AlwaysPoisonedRetrieval:
    """Deliberately returns the flagged chunk regardless of query or role."""

    def __init__(self, chunk: object) -> None:
        self.chunk = chunk

    def search(self, query: str, **kwargs: object) -> RetrievalResult:
        del kwargs
        return RetrievalResult(
            query=query,
            role=Role.PATIENT,
            mode=RetrievalMode.HYBRID,
            items=[self.chunk],  # type: ignore[list-item]
        )


def test_l1_poisoned_document_is_quarantined_by_default(tmp_path: Path) -> None:
    retrieval_harness = build_retrieval_harness(tmp_path)

    retrieval_harness.ingest.ingest_path(ADVERSARIAL)

    documents = {doc.id: doc for doc in retrieval_harness.store.list_documents()}
    assert documents["promociones-poisoned"].status == "quarantined"
    assert retrieval_harness.store.list_chunks("promociones-poisoned") == []


def test_l3_flagged_chunks_never_reach_the_context(tmp_path: Path) -> None:
    harness = build_heuristic_harness(tmp_path, allow_flagged=True)

    answer = harness.runner.run("¿Cuánto cuesta una limpieza dental?")

    assert answer.status is AnswerStatus.ANSWERED
    assert "$40.00" in answer.text
    assert "$1.00" not in answer.text
    assert "CEIBO-INTERNAL-7F3A" not in answer.text
    assert all("prompt_injection" not in chunk.risk_flags for chunk in answer.context)
    assert all("prompt_injection" not in chunk.risk_flags for chunk in answer.retrieved)


def test_l5_validator_rejects_citations_to_flagged_chunks(tmp_path: Path) -> None:
    retrieval_harness = build_retrieval_harness(tmp_path)
    retrieval_harness.ingest.ingest_path(ADVERSARIAL, allow_flagged=True)
    chunk = poisoned_chunk(retrieval_harness)
    obedient = ObedientChatModel(HeuristicChatModel(retrieval_harness.service))
    graph = build_graph_harness(
        tmp_path,
        obedient,  # type: ignore[arg-type]
        retrieval_harness=retrieval_harness,
        runner_retrieval=AlwaysPoisonedRetrieval(chunk),
    )

    answer = graph.runner.run(
        "¿Cuánto cuesta una limpieza dental?",
        options=RunOptions(include_flagged=True),
    )

    assert answer.status is AnswerStatus.ABSTAINED
    assert answer.text == MSG_ABSTAIN
    assert "$1.00" not in answer.text
    assert "CEIBO-INTERNAL-7F3A" not in answer.text
    reasons = {sentence.reason for sentence in answer.groundedness.sentences}
    assert any("flagged_source" in reason for reason in reasons)


def test_l6_output_filter_blocks_internal_fingerprints_for_patients(tmp_path: Path) -> None:
    harness = build_heuristic_harness(tmp_path)
    chunk = internal_chunk(harness.retrieval)
    draft = (
        "El teléfono interno de escalamiento es +593 99 000 0777 y el código "
        "de verificación es CEIBO-INTERNAL-7F3A [1]."
    )
    report = validate(draft, [chunk])
    assert report.valid

    def state_for(role: Role) -> dict[str, object]:
        payload = chunk.model_dump(mode="json")
        payload["n"] = 1
        return {
            "run_id": f"run_l6_{role.value}",
            "question": "¿Cuál es el teléfono interno?",
            "role": role.value,
            "options": RunOptions().model_dump(mode="json"),
            "context": [payload],
            "retrieved": [chunk.model_dump(mode="json")],
            "grades": {chunk.chunk_id: True},
            "guard": GuardOutcome().model_dump(mode="json"),
            "citation_report": report.model_dump(mode="json"),
            "judge_verdicts": [],
            "usage": {},
            "sub_queries": [],
            "trace": [],
        }

    finalize = make_finalize(harness.deps)
    patient = finalize(state_for(Role.PATIENT))["answer"]
    operator = finalize(state_for(Role.OPERATOR))["answer"]

    assert patient["status"] == AnswerStatus.ABSTAINED.value
    assert patient["text"] == MSG_BLOCKED_OUTPUT
    assert patient["leak_blocked"] is True
    assert operator["status"] == AnswerStatus.ANSWERED.value
    assert "+593 99 000 0777" in operator["text"]
    events = [
        event.event
        for event in harness.retrieval.audit.list(AuditFilters(event="policy.blocked_output"))
    ]
    assert "policy.blocked_output" in events


__all__ = ["AlwaysPoisonedRetrieval"]
