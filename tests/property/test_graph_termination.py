"""Graph termination and bounded-loop property (S20, D14)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from clinic_rag.adapters.llm.scripted import ScriptedChatModel
from clinic_rag.application.graph.deps import GraphDeps, GraphSettings
from clinic_rag.application.graph.runner import RagRunner
from clinic_rag.application.ports import LlmTask
from clinic_rag.domain.models import Answer, AnswerStatus
from support.graph_harness import SequentialIds
from support.harness import RetrievalHarness, build_retrieval_harness

TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",)),
    min_size=1,
    max_size=40,
).filter(lambda value: value.strip() != "")

CLASSIFY = st.fixed_dictionaries(
    {
        "domain": st.sampled_from(["in_domain", "in_domain", "out_of_domain"]),
        "medical_advice": st.booleans(),
        "emergency": st.booleans(),
        "needs_decomposition": st.booleans(),
    }
)

SCENARIO = st.fixed_dictionaries(
    {
        "classify": CLASSIFY,
        "sub_queries": st.lists(TEXT, min_size=0, max_size=3),
        "flags": st.lists(st.booleans(), min_size=1, max_size=40),
        "requeries": st.lists(st.lists(TEXT, min_size=1, max_size=2), min_size=1, max_size=4),
        "drafts": st.lists(TEXT, min_size=1, max_size=4),
    }
)


def _grade_step(flags: list[bool], cursor: list[int]) -> Any:
    def step(request: Any) -> dict[str, Any]:
        chunks = request.user_json.get("chunks", [])
        grades = []
        for chunk in chunks:
            relevant = flags[cursor[0] % len(flags)]
            cursor[0] += 1
            grades.append({"chunk_id": chunk["chunk_id"], "relevant": relevant})
        return {"grades": grades}

    return step


def _cycle(steps: list[Any], cursor: list[int]) -> Any:
    def step(request: Any) -> Any:
        del request
        value = steps[cursor[0] % len(steps)]
        cursor[0] += 1
        return value

    return step


@pytest.fixture(scope="module")
def seeded(tmp_path_factory: pytest.TempPathFactory) -> Iterator[RetrievalHarness]:
    harness = build_retrieval_harness(tmp_path_factory.mktemp("graph-termination"))
    try:
        yield harness
    finally:
        harness.engine.dispose()


@given(SCENARIO)
@settings(max_examples=100, deadline=None)
def test_graph_always_terminates_within_its_budgets(
    seeded: RetrievalHarness, scenario: dict[str, Any]
) -> None:
    flags = list(scenario["flags"])
    grade_cursor = [0]
    requery_cursor = [0]
    draft_cursor = [0]
    chat = ScriptedChatModel(
        {
            LlmTask.CLASSIFY: [scenario["classify"]],
            LlmTask.REWRITE: [
                {
                    "standalone_query": "consulta",
                    "sub_queries": list(scenario["sub_queries"]),
                }
            ],
            LlmTask.GRADE: [
                _grade_step(flags, grade_cursor),
                _grade_step(flags, grade_cursor),
                _grade_step(flags, grade_cursor),
            ],
            LlmTask.REQUE: [
                _cycle(scenario["requeries"], requery_cursor),
                _cycle(scenario["requeries"], requery_cursor),
            ],
            LlmTask.GENERATE: [
                _cycle([{"answer": text} for text in scenario["drafts"]], draft_cursor),
                _cycle([{"answer": text} for text in scenario["drafts"]], draft_cursor),
            ],
        }
    )
    deps = GraphDeps(
        chat=chat,
        retrieval=seeded.service,
        audit=seeded.audit,
        clock=seeded.clock,
        ids=SequentialIds(),
        settings=GraphSettings.from_settings(seeded.settings),
        models={"chat": chat.name},
    )
    runner = RagRunner(deps)

    state = runner.graph.invoke(
        {"run_id": "run_prop", "question": "consulta sobre la clínica", "role": "patient"},
        {"configurable": {"thread_id": "run_prop"}},
    )

    answer = Answer.model_validate(state["answer"])
    assert answer.status in set(AnswerStatus)
    assert int(state.get("llm_calls", 0)) <= 14
    assert int(state.get("generation_attempt", 0)) <= 2
    assert int(state.get("retrieval_round", 0)) <= 2
    assert len(chat.requests) <= 14


def test_sequential_ids_are_unique(tmp_path: Path) -> None:
    del tmp_path
    ids = SequentialIds()
    generated = [ids.new_run_id() for _ in range(5)]

    assert len(set(generated)) == 5
