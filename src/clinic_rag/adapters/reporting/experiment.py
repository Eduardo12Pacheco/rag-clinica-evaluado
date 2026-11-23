"""Experiment report assets: SVG charts and the generated Markdown file (S40).

The application layer renders the Markdown text; this adapter assembles the SVG
charts (``adapters/reporting/svg.py``) and owns the filesystem writes so the
hexagonal import contract stays intact.
"""

from __future__ import annotations

from pathlib import Path

from clinic_rag.adapters.reporting.svg import factor_bars_svg, grouped_bar_svg
from clinic_rag.application.experiments.report import (
    CHART_FACTORS,
    ExperimentResult,
    render_experiment_markdown,
)


def render_experiment_assets(result: ExperimentResult) -> dict[str, str]:
    """Return ``filename -> SVG`` for the report charts (deterministic)."""
    assets: dict[str, str] = {}
    for factor in CHART_FACTORS:
        values = result.factor_effects.get(factor)
        if not values:
            continue
        title = f"Efecto de {factor} en nDCG@{result.spec.reference_k}"
        assets[f"factor-{factor}.svg"] = factor_bars_svg(
            title=title,
            description=(
                f"Media marginal de nDCG@{result.spec.reference_k} por nivel del factor "
                f"{factor} en la corrida {result.run_id}."
            ),
            values=values,
        )
    grouped = _grouped_values(result)
    if grouped is not None:
        labels, series = grouped
        assets["ndcg-by-chunking.svg"] = grouped_bar_svg(
            title=f"nDCG@{result.spec.reference_k} por chunking y modo de recuperación",
            description=(
                "Comparación agrupada de la media de nDCG en la profundidad de "
                f"referencia para la corrida {result.run_id}."
            ),
            labels=labels,
            series=series,
        )
    return assets


def _grouped_values(
    result: ExperimentResult,
) -> tuple[list[str], dict[str, list[float]]] | None:
    reference = result.spec.reference_k
    at_reference = [run for run in result.runs if run.k == reference]
    if not at_reference:
        return None
    rerank_level = not any(not run.rerank for run in at_reference)
    analyzer = result.spec.grid.analyzer[0]
    selected = [
        run for run in at_reference if run.rerank is rerank_level and run.analyzer == analyzer
    ]
    if not selected:
        selected = at_reference
    labels = [
        value
        for value in result.spec.grid.chunking
        if any(run.chunking == value for run in selected)
    ]
    series: dict[str, list[float]] = {}
    for mode in result.spec.grid.retrieval:
        values: list[float] = []
        for label in labels:
            runs = [run for run in selected if run.chunking == label and run.retrieval == mode]
            values.append(
                round(sum(run.ndcg().mean for run in runs) / len(runs), 6) if runs else 0.0
            )
        series[mode] = values
    return labels, series


def write_experiment_docs(  # noqa: PLR0913 - explicit report inputs
    result: ExperimentResult,
    path: Path,
    *,
    section: str = "fake",
    assets_dir: Path | None = None,
    check: bool = False,
    real: ExperimentResult | None = None,
    real_assets_dir: Path | None = None,
) -> tuple[bool, str]:
    """Write or verify the Markdown report and its SVG charts."""
    markdown = render_experiment_markdown(result, section=section, real=real)
    fake_assets = render_experiment_assets(result)
    real_assets = render_experiment_assets(real) if real is not None else {}
    if check:
        current = path.read_text(encoding="utf-8") if path.exists() else ""
        changed = current != markdown
        changed = changed or _assets_drift(assets_dir, fake_assets)
        changed = changed or _assets_drift(real_assets_dir, real_assets)
        return changed, markdown
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markdown, encoding="utf-8")
    _write_assets(assets_dir, fake_assets)
    _write_assets(real_assets_dir, real_assets)
    return True, markdown


def _assets_drift(directory: Path | None, assets: dict[str, str]) -> bool:
    if directory is None:
        return False
    for name, content in assets.items():
        target = directory / name
        existing = target.read_text(encoding="utf-8") if target.exists() else ""
        if existing != content:
            return True
    return False


def _write_assets(directory: Path | None, assets: dict[str, str]) -> None:
    if directory is None:
        return
    directory.mkdir(parents=True, exist_ok=True)
    for name, content in assets.items():
        (directory / name).write_text(content, encoding="utf-8")


__all__ = ["render_experiment_assets", "write_experiment_docs"]
