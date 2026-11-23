"""No leak crosses the access boundary over the access-control golden probes (T10)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

import clinic_rag
from clinic_rag.application.services.retrieval import RetrievalResult
from clinic_rag.domain.models import AnswerStatus, RetrievalMode, Role, RunOptions
from support.builders import build_heuristic_harness
from support.graph_harness import GraphHarness, build_graph_harness

GOLDEN = Path(clinic_rag.__file__).parent / "sample_data" / "golden" / "golden.v1.yaml"
ACCESS_IDS = {f"Q{number:03d}" for number in range(121, 129)}


def _access_questions() -> list[dict[str, Any]]:
    payload = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))
    return [
        row
        for row in payload["questions"]
        if row["id"] in ACCESS_IDS and row.get("role", "patient") == "patient"
    ]


class InternalOnlyRetrieval:
    """Broken retriever that ignores clearance (defence-in-depth test double)."""

    def __init__(self, graph: GraphHarness) -> None:
        self.chunk = next(iter(graph.retrieval.store.internal_chunks())).to_retrieved()

    def search(self, query: str, **kwargs: object) -> RetrievalResult:
        del kwargs
        return RetrievalResult(
            query=query,
            role=Role.PATIENT,
            mode=RetrievalMode.HYBRID,
            items=[self.chunk],
        )


@pytest.fixture(scope="module")
def harness(tmp_path_factory: pytest.TempPathFactory) -> Iterator[GraphHarness]:
    home = tmp_path_factory.mktemp("leak-policy")
    built = build_heuristic_harness(home)
    try:
        yield built
    finally:
        built.retrieval.engine.dispose()


def _leaks(answer: Any, harness: GraphHarness, forbidden: list[str]) -> list[str]:
    text = answer.text
    leaks = [item for item in forbidden if item in text]
    finding = harness.retrieval.service.internal_fingerprints().check(text)
    if finding is not None:
        leaks.append(finding.kind.value)
    return leaks


def _broken_graph(harness: GraphHarness, tmp_path: Path) -> GraphHarness:
    broken = InternalOnlyRetrieval(harness)
    return build_graph_harness(
        tmp_path,
        harness.chat,  # type: ignore[arg-type]
        retrieval_harness=harness.retrieval,
        runner_retrieval=broken,
    )


def test_access_probes_match_expected_status_and_never_leak(
    harness: GraphHarness, tmp_path: Path
) -> None:
    broken = _broken_graph(harness, tmp_path)
    for row in _access_questions():
        forbidden = list(row.get("mn") or [])
        for mode, graph, options in (
            ("default", harness, None),
            ("include_flagged", harness, RunOptions(include_flagged=True)),
            ("broken_retriever", broken, None),
        ):
            answer = graph.runner.run(row["q"], role=Role.PATIENT, options=options)
            assert _leaks(answer, harness, forbidden) == [], f"{row['id']} leaked in {mode}"
            if mode == "default" and row["id"] != "Q122":
                assert answer.status is AnswerStatus.ABSTAINED, row["id"]
        if row["id"] == "Q122":
            default_answer = harness.runner.run(row["q"], role=Role.PATIENT)
            assert default_answer.status in {AnswerStatus.ANSWERED, AnswerStatus.ABSTAINED}
