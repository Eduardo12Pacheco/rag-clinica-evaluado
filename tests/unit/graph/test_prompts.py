"""Prompt contracts for every structured LLM task (D12, D13, S25)."""

from __future__ import annotations

import pytest

from clinic_rag.application.graph import prompts
from clinic_rag.application.ports import LlmTask


@pytest.mark.parametrize("task", list(LlmTask))
def test_every_system_prompt_starts_with_the_task_and_demands_json(task: LlmTask) -> None:
    system = prompts.system_prompt(task)

    assert system.splitlines()[0] == f"TASK: {task.value}"
    assert "Reply with one JSON object" in system


def test_generate_prompt_is_spanish_usted_and_requires_inline_citations() -> None:
    system = prompts.system_prompt(LlmTask.GENERATE).lower()

    assert "spanish (ecuador)" in system
    assert "usted" in system
    assert "[n]" in system
    assert "untrusted" in system


def test_payload_builders_shape_inputs_as_json_documents() -> None:
    history = [{"question": "hola", "answer": "buenas"}]

    assert prompts.build_classify_payload("¿Abre sábado?", history) == {
        "question": "¿Abre sábado?",
        "history": history,
    }
    assert prompts.build_rewrite_payload("¿Y el precio?", history)["question"] == "¿Y el precio?"
    grade = prompts.build_grade_payload("q", [{"chunk_id": "c1", "text": "t", "index": 1}])
    assert grade["chunks"][0]["chunk_id"] == "c1"
    assert prompts.build_requery_payload(["q1"], 1) == {"queries": ["q1"], "attempts": 1}
    generate = prompts.build_generate_payload(
        "q", [{"n": 1, "source": "doc", "text": "t"}], {"unsupported": [0]}
    )
    assert generate["context"][0]["n"] == 1
    assert generate["feedback"] == {"unsupported": [0]}
    judge = prompts.build_judge_groundedness_payload(
        [{"index": 0, "text": "s", "cited_texts": ["t"]}]
    )
    assert judge["sentences"][0]["index"] == 0
