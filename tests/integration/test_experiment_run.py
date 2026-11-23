"""Integration: reduced experiment grid over real ephemeral indexes (S40, D28)."""

from __future__ import annotations

from pathlib import Path

from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.adapters.observability.ids import UlidLikeIds
from clinic_rag.adapters.storage.clock import SystemClock
from clinic_rag.application.experiments.runner import (
    ExperimentRunner,
    ProgressUpdate,
)
from clinic_rag.application.experiments.spec import (
    ExperimentSpec,
    build_experiment_spec,
    expand_grid,
)
from clinic_rag.bootstrap import build_container
from clinic_rag.config import Settings


def _spec() -> ExperimentSpec:
    return build_experiment_spec(
        {
            "schema": "clinic_rag.experiment-spec/v1",
            "name": "reduced",
            "dataset": "golden.v1",
            "categories": ["single_hop"],
            "corpus": ["kb", "kb-internal", "adversarial"],
            "models": {"embeddings": "fake", "reranker": "fake"},
            "reference_k": 5,
            "grid": {
                "chunking": ["fixed_400_80", "markdown_600"],
                "analyzer": ["fold_stem"],
                "retrieval": ["bm25", "vector", "hybrid"],
                "rerank": [False],
                "k": [5],
            },
        }
    )


def _runner(tmp_path: Path) -> ExperimentRunner:
    repo = YamlDatasetRepository()
    return ExperimentRunner(
        runtime_factory=build_container,
        dataset_repository=repo,
        corpus_root=repo.root,
        settings=Settings(fake=True, home=tmp_path / "home"),
        clock=SystemClock(),
        ids=UlidLikeIds(),
    )


def test_reduced_grid_is_deterministic_and_dimensions_change_results(tmp_path) -> None:
    repo = YamlDatasetRepository()
    spec = _spec()
    updates: list[ProgressUpdate] = []
    first = _runner(tmp_path).run(spec, progress_cb=updates.append)

    assert len(expand_grid(spec)) == 6
    assert len(first.index_variants) == 2
    assert len(first.runs) == 6
    assert {variant.chunking for variant in first.index_variants} == {
        "fixed_400_80",
        "markdown_600",
    }
    assert first.index_variants[0].n_chunks != first.index_variants[1].n_chunks
    assert first.dataset.n == 134
    assert first.dataset.sha256 == repo.load_golden().sha256
    assert first.best.reference_k == 5
    assert first.best.run_id in {run.id for run in first.runs}
    assert set(first.factor_effects["retrieval"]) == {"bm25", "vector", "hybrid"}
    assert set(first.factor_effects["k"]) == {"5"}
    assert updates[-1].completed == updates[-1].total == 8

    for run in first.runs:
        ndcg = run.metrics["ndcg@5"]
        assert ndcg.n == 40
        assert ndcg.ci_low <= ndcg.mean <= ndcg.ci_high
        assert run.per_category["single_hop"]["ndcg@5"].n == 40
        assert run.latency_ms.p50 > 0

    by_mode = {
        run.retrieval: run.metrics["ndcg@5"].mean
        for run in first.runs
        if run.chunking == "markdown_600"
    }
    assert len(set(by_mode.values())) > 1

    second = _runner(tmp_path).run(spec)
    first_runs = [run.model_dump(mode="json", exclude={"latency_ms"}) for run in first.runs]
    second_runs = [run.model_dump(mode="json", exclude={"latency_ms"}) for run in second.runs]
    assert first_runs == second_runs
    assert first.factor_effects == second.factor_effects
