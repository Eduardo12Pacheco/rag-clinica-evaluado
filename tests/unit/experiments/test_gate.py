"""Experiment regression gate (S40, S41, D28)."""

from __future__ import annotations

from clinic_rag.application.evaluation.report import LatencyResult, MetricSummary
from clinic_rag.application.experiments.gate import ExperimentGate
from clinic_rag.application.experiments.report import (
    BestRun,
    ExperimentDataset,
    ExperimentEnvironment,
    ExperimentResult,
    ExperimentRun,
    IndexVariant,
)
from clinic_rag.application.experiments.spec import build_experiment_spec


def _spec(**overrides: object):
    raw: dict[str, object] = {
        "schema": "clinic_rag.experiment-spec/v1",
        "name": "gate",
        "dataset": "golden.v1",
        "categories": ["single_hop"],
        "corpus": ["kb"],
        "models": {"embeddings": "fake", "reranker": "none"},
        "selection_metric": "ndcg",
        "reference_k": 5,
        "grid": {
            "chunking": ["markdown_600"],
            "analyzer": ["fold_stem"],
            "retrieval": ["hybrid"],
            "rerank": [False],
            "k": [5],
        },
    }
    raw.update(overrides)
    return build_experiment_spec(raw)


def _result(
    *,
    ndcg: float = 0.60,
    recall: float = 0.70,
    sha: str = "a" * 64,
    spec=None,
) -> ExperimentResult:
    active = spec or _spec()
    run = ExperimentRun(
        id="markdown_600|fold_stem|hybrid|rerank=0|k=5",
        chunking="markdown_600",
        analyzer="fold_stem",
        retrieval="hybrid",
        rerank=False,
        k=5,
        questions=40,
        metrics={
            "recall@5": MetricSummary(
                mean=recall, ci_low=recall - 0.05, ci_high=recall + 0.05, n=40
            ),
            "ndcg@5": MetricSummary(mean=ndcg, ci_low=ndcg - 0.05, ci_high=ndcg + 0.05, n=40),
            "mrr@10": MetricSummary(mean=0.6, ci_low=0.5, ci_high=0.7, n=40),
        },
        per_category={},
        latency_ms=LatencyResult(p50=3.0, p95=8.0),
    )
    return ExperimentResult(
        run_id="run_test",
        ts="2026-12-01T09:00:00Z",
        profile="fake",
        spec=active,
        environment=ExperimentEnvironment(
            profile="fake",
            python="3.12.0",
            platform="Linux",
            created_at="2026-12-01T09:00:00Z",
            embeddings="fake",
            reranker="fake",
            vector_backend="sqlite-vec",
        ),
        dataset=ExperimentDataset(name="golden.v1", version=1, sha256=sha, n=40),
        index_variants=[
            IndexVariant(
                chunking="markdown_600",
                analyzer="fold_stem",
                embedder="fake",
                profile="fake-hash-256",
                n_documents=16,
                n_chunks=86,
            )
        ],
        runs=[run],
        best=BestRun(reference_k=5, run_id=run.id, metric="ndcg@5", value=ndcg),
        factor_effects={},
    )


def test_gate_passes_identical_runs() -> None:
    result = ExperimentGate().check(_result(), _result())
    assert result.ok is True
    assert result.exit_code == 0
    assert result.failures == []


def test_gate_fails_when_a_configuration_drops_more_than_the_tolerance() -> None:
    baseline = _result(ndcg=0.65, recall=0.75)
    current = _result(ndcg=0.63, recall=0.74)
    result = ExperimentGate(max_drop=0.01).check(current, baseline)
    assert result.ok is False
    assert result.exit_code == 1
    assert any("markdown_600|fold_stem|hybrid|rerank=0|k=5" in item for item in result.failures)
    assert any("ndcg@5" in item for item in result.failures)


def test_gate_tolerates_small_noise() -> None:
    result = ExperimentGate(max_drop=0.01).check(_result(ndcg=0.599), _result(ndcg=0.605))
    assert result.ok is True


def test_gate_uses_exit_four_for_dataset_or_spec_mismatch() -> None:
    dataset_mismatch = ExperimentGate().check(_result(sha="b" * 64), _result())
    assert dataset_mismatch.ok is False
    assert dataset_mismatch.exit_code == 4
    assert any("dataset" in item.lower() for item in dataset_mismatch.failures)

    changed_spec = _spec(name="other")
    spec_mismatch = ExperimentGate().check(_result(spec=changed_spec), _result())
    assert spec_mismatch.exit_code == 4
    assert any("spec" in item.lower() for item in spec_mismatch.failures)


def test_gate_reports_missing_runs() -> None:
    current = _result()
    current = current.model_copy(update={"runs": []})
    result = ExperimentGate().check(current, _result())
    assert result.ok is False
    assert result.exit_code == 1
    assert any("missing" in item for item in result.failures)
