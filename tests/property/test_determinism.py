"""The fake profile is byte-deterministic apart from ids and timings (S32, T10)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

import clinic_rag
from support.builders import build_heuristic_harness

GOLDEN = Path(clinic_rag.__file__).parent / "sample_data" / "golden" / "golden.v1.yaml"
VOLATILE = {"run_id", "trace_id", "latency_ms"}


def _questions() -> list[str]:
    payload = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))
    answerable = [
        row
        for row in payload["questions"]
        if row.get("exp", "answer") == "answer"
        and row.get("cat") in {"single_hop", "multi_hop", "paraphrase"}
    ]
    return [str(row["q"]) for row in answerable][:30]


def _stable(answer: Any) -> dict[str, Any]:
    payload = json.loads(answer.model_dump_json())
    return {key: value for key, value in payload.items() if key not in VOLATILE}


def test_thirty_golden_questions_are_byte_deterministic(tmp_path: Path) -> None:
    harness = build_heuristic_harness(tmp_path)
    try:
        for question in _questions():
            first = harness.runner.run(question)
            second = harness.runner.run(question)
            assert _stable(first) == _stable(second), question
    finally:
        harness.retrieval.engine.dispose()


__all__: list[str] = []
