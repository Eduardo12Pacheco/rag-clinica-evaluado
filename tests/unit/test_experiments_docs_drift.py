"""Committed ``docs/EXPERIMENTS.md`` and SVG charts match the baseline JSON (S40)."""

from __future__ import annotations

import json
from pathlib import Path

from clinic_rag.adapters.reporting.experiment import (
    render_experiment_assets,
    write_experiment_docs,
)
from clinic_rag.application.experiments.report import (
    ExperimentResult,
    render_experiment_markdown,
)

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "evals" / "results" / "experiments.fake.json"
DOCS = ROOT / "docs" / "EXPERIMENTS.md"
ASSETS = ROOT / "docs" / "assets" / "experiments"
REAL = ROOT / "evals" / "results" / "experiments.real.json"
REAL_ASSETS = ROOT / "docs" / "assets" / "experiments-real"


def _result() -> ExperimentResult:
    return ExperimentResult.model_validate(json.loads(BASELINE.read_text(encoding="utf-8")))


def test_committed_baseline_validates_and_has_72_runs() -> None:
    result = _result()
    assert result.schema_version == "clinic_rag.experiment/v1"
    assert len(result.runs) == 72
    assert len(result.index_variants) == 4
    assert result.best.reference_k == 5
    assert result.best.run_id in {run.id for run in result.runs}
    for run in result.runs:
        assert run.metrics
        for metric in run.metrics.values():
            assert metric.ci_low <= metric.mean <= metric.ci_high


def _real() -> ExperimentResult | None:
    if not REAL.exists():
        return None
    return ExperimentResult.model_validate(json.loads(REAL.read_text(encoding="utf-8")))


def test_markdown_is_generated_from_the_committed_json() -> None:
    result = _result()
    expected = render_experiment_markdown(result, section="fake", real=_real())
    assert DOCS.read_text(encoding="utf-8") == expected
    if REAL.exists():
        assert "## Medición con modelos reales" in expected


def test_svg_charts_match_the_committed_assets() -> None:
    result = _result()
    assets = render_experiment_assets(result)
    assert "factor-chunking.svg" in assets
    assert "ndcg-by-chunking.svg" in assets
    for name, content in assets.items():
        assert (ASSETS / name).read_text(encoding="utf-8") == content
    real = _real()
    if real is not None:
        for name, content in render_experiment_assets(real).items():
            assert (REAL_ASSETS / name).read_text(encoding="utf-8") == content


def test_writer_check_mode_reports_no_drift() -> None:
    changed, _ = write_experiment_docs(
        _result(),
        DOCS,
        section="fake",
        assets_dir=ASSETS,
        check=True,
        real=_real(),
        real_assets_dir=REAL_ASSETS,
    )
    assert changed is False
