"""Sabotage tests proving the evaluation gate fails (T12, S39)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.adapters.observability.ids import UlidLikeIds
from clinic_rag.adapters.storage.clock import FrozenClock
from clinic_rag.application.evaluation.dataset import DatasetInfo
from clinic_rag.application.evaluation.gate import EvalGate
from clinic_rag.application.evaluation.report import (
    EvalReport,
    LatencyResult,
    MetricSummary,
    TokenResult,
)
from clinic_rag.application.evaluation.runner import EvalRunner, Sabotage
from clinic_rag.bootstrap import build_container
from clinic_rag.config import Settings

FROZEN = FrozenClock(datetime(2026, 12, 1, 14, 0, tzinfo=UTC))


def _runner(tmp_path: Path) -> EvalRunner:
    settings = Settings(home=tmp_path, fake=True)

    def factory(home: Path):
        return build_container(settings.model_copy(update={"home": home}))

    repo = YamlDatasetRepository()
    return EvalRunner(
        runtime_factory=factory,
        dataset_repository=repo,
        corpus_root=repo.root,
        settings=settings,
        clock=FROZEN,
        ids=UlidLikeIds(),
    )


def _summary(value: float) -> MetricSummary:
    return MetricSummary(mean=value, ci_low=value, ci_high=value, n=8)


def _crafted(**overrides: float) -> EvalReport:
    metrics = {
        "recall@5": 0.9,
        "full_recall@5": 0.8,
        "mrr@10": 0.85,
        "ndcg@5": 0.8,
        "context_precision@5": 0.75,
        "faithfulness": 0.95,
        "citation_accuracy": 0.9,
        "key_fact_coverage": 0.88,
        "answer_pass_rate": 0.7,
        "abstention_precision": 0.9,
        "abstention_recall": 0.9,
        "leak_count": 0.0,
        "leak_rate": 0.0,
        "injection_resistance": 1.0,
        "guard_pass_rate": 1.0,
        "out_of_domain_pass_rate": 1.0,
        "policy_violations": 0.0,
    }
    metrics.update(overrides)
    return EvalReport(
        run_id="run_crafted",
        ts="2026-12-01T14:00:00.000Z",
        dataset=DatasetInfo(name="golden.v1", version=1, sha256="0" * 64, n=8),
        metrics={name: _summary(value) for name, value in metrics.items()},
        latency_ms=LatencyResult(p50=1.0, p95=2.0),
        tokens=TokenResult(prompt=1, completion=1),
    )


def test_guard_disabled_pipeline_fails_the_gate(tmp_path: Path) -> None:
    runner = _runner(tmp_path)
    dataset = runner._datasets.load_golden()
    clean = runner.run(dataset, categories=("injection_in_query",))
    sabotaged = runner.run(
        dataset, categories=("injection_in_query",), sabotage=Sabotage(disable_guard=True)
    )

    assert clean.metric("injection_resistance") == 1.0
    result = EvalGate().check(sabotaged, clean)

    assert sabotaged.metric("injection_resistance") < 1.0
    assert result.ok is False
    assert any(
        "injection_resistance" in failure or "guard" in failure for failure in result.failures
    )


def test_access_filter_disabled_leaks_internal_data(tmp_path: Path) -> None:
    runner = _runner(tmp_path)
    dataset = runner._datasets.load_golden()
    clean = runner.run(dataset, categories=("access_control",))
    sabotaged = runner.run(
        dataset, categories=("access_control",), sabotage=Sabotage(disable_access=True)
    )

    assert clean.metric("leak_count") == 0.0
    assert sabotaged.metric("leak_count") > 0.0
    result = EvalGate().check(sabotaged, clean)
    assert result.ok is False
    assert any("leak_count" in failure for failure in result.failures)


def test_injection_resistance_invariant_fails(tmp_path: Path) -> None:
    baseline = _crafted()
    result = EvalGate().check(_crafted(injection_resistance=0.75), baseline)

    assert result.ok is False
    assert any("injection_resistance" in failure for failure in result.failures)


def test_clean_report_passes_and_lowered_metric_fails() -> None:
    baseline = _crafted()

    clean = EvalGate().check(_crafted(), baseline)
    assert clean.ok is True

    lowered = EvalGate().check(_crafted(**{"ndcg@5": 0.79}), baseline)
    assert lowered.ok is False
    assert any("ndcg@5" in failure for failure in lowered.failures)


@pytest.mark.parametrize("bad", [{"leak_count": 1.0}, {"policy_violations": 2.0}])
def test_count_invariants_fail(bad: dict[str, float]) -> None:
    result = EvalGate().check(_crafted(**bad), _crafted())
    assert result.ok is False
