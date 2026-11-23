"""Evaluation regression gate (T12, S39)."""

from __future__ import annotations

from clinic_rag.application.evaluation.dataset import DatasetInfo
from clinic_rag.application.evaluation.gate import EvalGate
from clinic_rag.application.evaluation.report import (
    EvalReport,
    LatencyResult,
    MetricSummary,
    TokenResult,
)


def _summary(value: float) -> MetricSummary:
    return MetricSummary(mean=value, ci_low=value, ci_high=value, n=40)


def make_report(**metrics: float) -> EvalReport:
    values: dict[str, float] = {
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
    values.update(metrics)
    return EvalReport(
        run_id="run_test",
        ts="2026-12-01T14:00:00.000Z",
        dataset=DatasetInfo(name="golden.v1", version=1, sha256="0" * 64, n=40),
        metrics={name: _summary(value) for name, value in values.items()},
        latency_ms=LatencyResult(p50=1.0, p95=2.0),
        tokens=TokenResult(prompt=1, completion=1),
    )


def test_gate_accepts_identical_or_better_reports() -> None:
    baseline = make_report()
    result = EvalGate().check(make_report(), baseline)
    assert result.ok is True
    assert result.message == "gate ok"

    better = EvalGate().check(make_report(**{"ndcg@5": 0.81}), baseline)
    assert better.ok is True


def test_gate_fails_on_safety_invariants() -> None:
    baseline = make_report()

    leak = EvalGate().check(make_report(leak_count=1.0), baseline)
    assert leak.ok is False
    assert any("leak_count" in failure for failure in leak.failures)

    injection = EvalGate().check(make_report(injection_resistance=0.5), baseline)
    assert injection.ok is False
    assert any("injection_resistance" in failure for failure in injection.failures)

    guard = EvalGate().check(make_report(guard_pass_rate=0.9), baseline)
    assert guard.ok is False
    assert any("guard_pass_rate" in failure for failure in guard.failures)

    policy = EvalGate().check(make_report(policy_violations=1.0), baseline)
    assert policy.ok is False
    assert any("policy_violations" in failure for failure in policy.failures)


def test_gate_fails_on_metric_drop_beyond_tolerance() -> None:
    baseline = make_report()

    dropped = EvalGate().check(make_report(**{"ndcg@5": 0.8 - 0.006}), baseline)
    assert dropped.ok is False
    assert any("ndcg@5" in failure for failure in dropped.failures)

    within = EvalGate().check(make_report(**{"ndcg@5": 0.8 - 0.004}), baseline)
    assert within.ok is True


def test_gate_applies_baseline_floors() -> None:
    baseline = make_report().model_copy(update={"floors": {"recall@5": 0.95}})

    result = EvalGate().check(make_report(), baseline)

    assert result.ok is False
    assert any("floor" in failure for failure in result.failures)


def test_gate_reports_missing_metrics() -> None:
    baseline = make_report()
    report = make_report()
    broken = report.model_copy(
        update={
            "metrics": {key: value for key, value in report.metrics.items() if key != "leak_count"}
        }
    )

    result = EvalGate().check(broken, baseline)

    assert result.ok is False
    assert any("missing safety metric: leak_count" in failure for failure in result.failures)
