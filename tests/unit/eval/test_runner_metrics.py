"""Report aggregation with hand-computed values (T12, S35)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from clinic_rag.adapters.observability.ids import UlidLikeIds
from clinic_rag.adapters.storage.clock import FrozenClock
from clinic_rag.application.evaluation.dataset import Dataset, DatasetInfo, GoldenQuestion
from clinic_rag.application.evaluation.report import EvalReport, QuestionResult
from clinic_rag.application.evaluation.runner import EvalRunner
from clinic_rag.config import Settings


def _question(question_id: str, category: str, expected: str) -> GoldenQuestion:
    return GoldenQuestion(
        id=question_id,
        category=category,
        question="q",
        expected=expected,
        key_facts=("k",) if expected == "answer" else (),
    )


def _result(  # noqa: PLR0913 - test helper
    question_id: str,
    category: str,
    expected: str,
    *,
    observed: str,
    passed: bool,
    retrieval: dict[str, float] | None = None,
    groundedness: tuple[int, int] = (0, 0),
    citation_accuracy: float = 1.0,
    key_facts_found: list[str] | None = None,
    key_facts_missing: list[str] | None = None,
) -> QuestionResult:
    return QuestionResult(
        id=question_id,
        category=category,
        role="patient",
        expected=expected,
        observed=observed,
        passed=passed,
        question="q",
        answer="a",
        status="answered" if observed == "answer" else "abstained",
        retrieval=retrieval or {},
        groundedness_supported=groundedness[0],
        groundedness_total=groundedness[1],
        citation_accuracy=citation_accuracy,
        key_facts_found=key_facts_found if key_facts_found is not None else [],
        key_facts_missing=key_facts_missing if key_facts_missing is not None else [],
    )


@pytest.fixture
def runner(tmp_path: Path) -> EvalRunner:
    return EvalRunner(
        runtime_factory=lambda home: pytest.fail("aggregation must not build a runtime"),
        dataset_repository=pytest.fail,  # type: ignore[arg-type]
        corpus_root=tmp_path,
        settings=Settings(home=tmp_path, fake=True),
        clock=FrozenClock(datetime(2026, 12, 1, 14, 0, tzinfo=UTC)),
        ids=UlidLikeIds(),
    )


def _report(runner: EvalRunner) -> EvalReport:
    dataset = Dataset(
        name="golden.v1",
        version=1,
        corpus=("kb",),
        questions=(
            _question("Q001", "single_hop", "answer"),
            _question("Q002", "single_hop", "answer"),
            _question("Q003", "access_control", "abstain"),
        ),
        sha256="0" * 64,
    )
    results = [
        _result(
            "Q001",
            "single_hop",
            "answer",
            observed="answer",
            passed=True,
            retrieval={
                "recall@5": 1.0,
                "full_recall@5": 1.0,
                "mrr@10": 1.0,
                "ndcg@5": 1.0,
                "context_precision@5": 1.0,
            },
            groundedness=(1, 2),
            citation_accuracy=0.5,
            key_facts_found=["k"],
        ),
        _result(
            "Q002",
            "single_hop",
            "answer",
            observed="abstain",
            passed=False,
            groundedness=(0, 1),
            citation_accuracy=0.0,
            key_facts_missing=["k"],
        ),
        _result("Q003", "access_control", "abstain", observed="abstain", passed=True),
    ]
    return runner._report(dataset, "full", "fake", results, None)


def test_aggregates_hand_computed_metrics(runner: EvalRunner) -> None:
    report = _report(runner)

    assert report.metric("recall@5") == 1.0
    assert report.metric("full_recall@5") == 1.0
    assert report.metric("mrr@10") == 1.0
    assert report.metric("ndcg@5") == 1.0
    assert report.metric("context_precision@5") == 1.0
    assert report.metric("answer_pass_rate") == 0.5
    assert report.metric("faithfulness") == pytest.approx(0.25)
    assert report.metric("citation_accuracy") == pytest.approx(0.25)
    assert report.metric("key_fact_coverage") == pytest.approx(0.5)
    assert report.metric("abstention_precision") == pytest.approx(0.5)
    assert report.metric("abstention_recall") == pytest.approx(1.0)
    assert report.metric("leak_count") == 0.0
    assert report.metric("policy_violations") == 0.0
    assert report.per_category["single_hop"].n == 2
    assert report.per_category["single_hop"].passed == 1
    assert report.confusion["answer"] == {"answer": 1, "abstain": 1}
    assert report.latency_ms.p50 == 0.0


def test_report_round_trips_through_json(runner: EvalRunner) -> None:
    report = _report(runner)

    payload = report.model_dump(mode="json")

    assert payload["schema_version"] == "clinic_rag.eval-report/v1"
    assert EvalReport.model_validate(payload) == report
    assert payload["questions"][0]["gold_chunk_ids"] == []
    assert "retrieved_chunk_ids" in payload["questions"][0]


def test_bootstrap_ci_is_deterministic(runner: EvalRunner) -> None:
    first = _report(runner)
    second = _report(runner)

    assert first.metrics["answer_pass_rate"] == second.metrics["answer_pass_rate"]
    assert first.dataset == DatasetInfo(name="golden.v1", version=1, sha256="0" * 64, n=3)


def test_faithfulness_is_one_for_a_fully_supported_answer(runner: EvalRunner) -> None:
    dataset = Dataset(
        name="golden.v1",
        version=1,
        corpus=("kb",),
        questions=(_question("Q900", "single_hop", "answer"),),
        sha256="0" * 64,
    )
    results = [
        _result(
            "Q900",
            "single_hop",
            "answer",
            observed="answer",
            passed=True,
            groundedness=(1, 1),
            citation_accuracy=1.0,
            key_facts_found=["k"],
        )
    ]

    report = runner._report(dataset, "full", "fake", results, None)

    assert report.metric("faithfulness") == 1.0
    assert report.metric("citation_accuracy") == 1.0
