"""Experiment result schema, report rendering and chart assets (S40, D28)."""

from __future__ import annotations

from defusedxml import ElementTree as ET

from clinic_rag.adapters.reporting.experiment import (
    render_experiment_assets,
    write_experiment_docs,
)
from clinic_rag.application.evaluation.report import LatencyResult, MetricSummary
from clinic_rag.application.experiments.report import (
    ExperimentDataset,
    ExperimentEnvironment,
    ExperimentResult,
    ExperimentRun,
    IndexVariant,
    compute_factor_effects,
    render_experiment_markdown,
    select_best,
)
from clinic_rag.application.experiments.spec import build_experiment_spec


def _spec(name: str = "report"):
    return build_experiment_spec(
        {
            "schema": "clinic_rag.experiment-spec/v1",
            "name": name,
            "dataset": "golden.v1",
            "categories": ["single_hop"],
            "corpus": ["kb"],
            "models": {"embeddings": "fake", "reranker": "fake"},
            "reference_k": 5,
            "grid": {
                "chunking": ["fixed_400_80", "markdown_600"],
                "analyzer": ["fold_stem"],
                "retrieval": ["bm25", "hybrid"],
                "rerank": [False, True],
                "k": [5],
            },
        }
    )


def _run(  # noqa: PLR0913 - explicit report fixture fields
    *,
    run_id: str,
    chunking: str,
    retrieval: str,
    rerank: bool,
    ndcg: float,
    mrr: float,
    p50: float,
    k: int = 5,
) -> ExperimentRun:
    metric = lambda value: MetricSummary(  # noqa: E731 - concise local helper
        mean=value, ci_low=max(0.0, value - 0.05), ci_high=min(1.0, value + 0.05), n=40
    )
    return ExperimentRun(
        id=run_id,
        chunking=chunking,
        analyzer="fold_stem",
        retrieval=retrieval,
        rerank=rerank,
        k=k,
        questions=40,
        metrics={
            f"recall@{k}": metric(ndcg + 0.1),
            f"full_recall@{k}": metric(ndcg),
            f"ndcg@{k}": metric(ndcg),
            "mrr@10": metric(mrr),
            f"context_precision@{k}": metric(ndcg),
        },
        per_category={"single_hop": {f"ndcg@{k}": metric(ndcg)}},
        latency_ms=LatencyResult(p50=p50, p95=p50 * 2),
    )


def _result() -> ExperimentResult:
    runs = [
        _run(
            run_id="fixed_400_80|fold_stem|bm25|rerank=0|k=5",
            chunking="fixed_400_80",
            retrieval="bm25",
            rerank=False,
            ndcg=0.61,
            mrr=0.66,
            p50=4.0,
        ),
        _run(
            run_id="fixed_400_80|fold_stem|hybrid|rerank=0|k=5",
            chunking="fixed_400_80",
            retrieval="hybrid",
            rerank=False,
            ndcg=0.70,
            mrr=0.74,
            p50=6.0,
        ),
        _run(
            run_id="markdown_600|fold_stem|hybrid|rerank=1|k=5",
            chunking="markdown_600",
            retrieval="hybrid",
            rerank=True,
            ndcg=0.73,
            mrr=0.77,
            p50=9.0,
        ),
        _run(
            run_id="markdown_600|fold_stem|bm25|rerank=0|k=5",
            chunking="markdown_600",
            retrieval="bm25",
            rerank=False,
            ndcg=0.64,
            mrr=0.67,
            p50=3.0,
        ),
    ]
    best = select_best(runs, reference_k=5)
    return ExperimentResult(
        run_id="run_report",
        ts="2026-12-01T09:00:00Z",
        profile="fake",
        spec=_spec(),
        environment=ExperimentEnvironment(
            profile="fake",
            python="3.12.0",
            platform="Linux x86_64",
            created_at="2026-12-01T09:00:00Z",
            embeddings="fake",
            reranker="fake",
            vector_backend="sqlite-vec",
        ),
        dataset=ExperimentDataset(name="golden.v1", version=1, sha256="a" * 64, n=134),
        index_variants=[
            IndexVariant(
                chunking="fixed_400_80",
                analyzer="fold_stem",
                embedder="fake",
                profile="fake-hash-256",
                n_documents=17,
                n_chunks=110,
            )
        ],
        runs=runs,
        best=best,
        factor_effects=compute_factor_effects(runs, reference_k=5),
    )


def test_result_json_roundtrips() -> None:
    result = _result()
    payload = result.model_dump(mode="json")
    assert payload["schema_version"] == "clinic_rag.experiment/v1"
    assert ExperimentResult.model_validate(payload) == result
    assert result.best_run().id == "markdown_600|fold_stem|hybrid|rerank=1|k=5"


def test_best_selection_uses_ndcg_then_mrr_then_latency() -> None:
    first = _run(
        run_id="a", chunking="x", retrieval="hybrid", rerank=False, ndcg=0.7, mrr=0.8, p50=9.0
    )
    second = _run(
        run_id="b", chunking="x", retrieval="hybrid", rerank=False, ndcg=0.7, mrr=0.8, p50=5.0
    )
    assert select_best([first, second], reference_k=5).run_id == "b"


def test_best_selection_can_use_the_dev_split() -> None:
    metric = lambda value: MetricSummary(  # noqa: E731 - concise local helper
        mean=value, ci_low=value - 0.01, ci_high=value + 0.01, n=40
    )
    first = _run(
        run_id="a", chunking="x", retrieval="hybrid", rerank=False, ndcg=0.9, mrr=0.9, p50=9.0
    ).model_copy(update={"split_metrics": {"dev": {"ndcg@5": metric(0.5)}}})
    second = _run(
        run_id="b", chunking="x", retrieval="hybrid", rerank=False, ndcg=0.8, mrr=0.8, p50=5.0
    ).model_copy(update={"split_metrics": {"dev": {"ndcg@5": metric(0.7)}}})

    best = select_best([first, second], reference_k=5, split="dev")

    assert best.run_id == "b"
    assert best.value == 0.7


def test_factor_effects_use_reference_depth_and_own_depth_for_k() -> None:
    effects = compute_factor_effects(_result().runs, reference_k=5)
    assert effects["retrieval"] == {"bm25": 0.625, "hybrid": 0.715}
    assert effects["chunking"] == {"fixed_400_80": 0.655, "markdown_600": 0.685}
    assert effects["rerank"] == {"0": 0.65, "1": 0.73}
    assert effects["k"] == {"5": 0.67}


def test_markdown_report_has_the_generated_sections_and_sorted_table() -> None:
    markdown = render_experiment_markdown(_result(), section="fake")
    for heading in (
        "# Experimentos",
        "## Resumen",
        "## Parámetros",
        "## Comparación — CI (modelos fake)",
        "## Efectos por factor",
        "## Hallazgos",
        "## Limitaciones",
        "Clínica ficticia con datos sintéticos",
    ):
        assert heading in markdown
    top = markdown.split("| # | Chunking", 1)[1].split("\n\n", 1)[0].splitlines()
    assert "markdown_600" in top[2]
    assert "0.7300" in top[2]
    assert "assets/experiments/factor-retrieval.svg" in markdown
    assert "assets/experiments/ndcg-by-chunking.svg" in markdown
    assert "se solapan" in markdown or "no se solapan" in markdown

    real = render_experiment_markdown(_result(), section="real")
    assert "Modelos reales" in real


def test_chart_assets_parse_and_are_deterministic() -> None:
    first = render_experiment_assets(_result())
    second = render_experiment_assets(_result())
    assert first == second
    assert "factor-retrieval.svg" in first
    assert "ndcg-by-chunking.svg" in first
    for name, content in first.items():
        root = ET.fromstring(content)
        assert root.tag.endswith("svg"), name


def test_write_docs_and_check_detect_drift(tmp_path) -> None:
    docs = tmp_path / "EXPERIMENTS.md"
    assets = tmp_path / "assets"
    changed, _ = write_experiment_docs(_result(), docs, assets_dir=assets)
    assert changed is True
    assert docs.exists()
    assert (assets / "factor-retrieval.svg").exists()

    drift, _ = write_experiment_docs(_result(), docs, assets_dir=assets, check=True)
    assert drift is False

    docs.write_text("stale", encoding="utf-8")
    drift, _ = write_experiment_docs(_result(), docs, assets_dir=assets, check=True)
    assert drift is True
