"""The public ``ClinicRag`` facade over the composition root (S1, T11)."""

from __future__ import annotations

from pathlib import Path

import pytest

import clinic_rag
from clinic_rag import (
    AnswerStatus,
    Classification,
    ClinicRag,
    Role,
    Settings,
)

SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"
KB = SAMPLE / "kb"
INTERNAL = SAMPLE / "kb-internal"


@pytest.fixture
def rag(tmp_path: Path):
    instance = ClinicRag.from_settings(Settings(home=tmp_path, fake=True))
    instance.ingest_path(KB)
    instance.ingest_path(INTERNAL)
    with instance:
        yield instance


def test_ask_returns_a_cited_answer(rag: ClinicRag) -> None:
    answer = rag.ask("¿Cuánto cuesta la limpieza dental?")

    assert answer.status is AnswerStatus.ANSWERED
    assert "$40.00" in answer.text
    assert answer.citations
    assert "[1]" in answer.text
    assert answer.role is Role.PATIENT
    assert answer.trace_id
    assert answer.trace_id == answer.run_id


def test_search_is_role_bound(rag: ClinicRag) -> None:
    question = "teléfono interno de escalamiento de recepción"

    patient = rag.search(question, role=Role.PATIENT)
    operator = rag.search(question, role=Role.OPERATOR)

    assert all(item.classification is Classification.PUBLIC for item in patient)
    assert any(item.doc_id == "protocolo-recepcion" for item in operator)


def test_list_documents_applies_the_role_clearance(rag: ClinicRag) -> None:
    patient = rag.list_documents(Role.PATIENT)
    operator = rag.list_documents(Role.OPERATOR)

    assert len(patient) == 15
    assert len(operator) == 16
    assert {doc.id for doc in patient}.isdisjoint({"protocolo-recepcion"})


def test_stream_yields_typed_events_and_the_answer(rag: ClinicRag) -> None:
    events = list(rag.stream("¿Cuál es el horario de atención?"))

    assert events[0].type == "run_started"
    assert events[-1].type == "done"
    answer_events = [event for event in events if event.type == "answer"]
    assert answer_events
    assert answer_events[-1].data["status"] == AnswerStatus.ANSWERED.value
    assert answer_events[-1].data["citations"]


def test_ingest_path_is_idempotent(rag: ClinicRag) -> None:
    report = rag.ingest_path(KB)

    assert report.added == 0
    assert report.unchanged == 15


class _ClosableRuntime:
    def __init__(self) -> None:
        self.closed = 0

    def close(self) -> None:
        self.closed += 1


def test_context_manager_closes_the_runtime() -> None:
    runtime = _ClosableRuntime()

    with ClinicRag(runtime) as instance:  # type: ignore[arg-type]
        assert instance is not None

    assert runtime.closed == 1
