"""``clinic-rag experiment``: grid runner, comparison report and gate (S40/S41)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, cast

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table

import clinic_rag
from clinic_rag.adapters.cli.commands._shared import current_settings
from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.adapters.observability.environment import collect_environment
from clinic_rag.adapters.observability.ids import UlidLikeIds
from clinic_rag.adapters.reporting.experiment import (
    render_experiment_assets,
    write_experiment_docs,
)
from clinic_rag.adapters.reporting.store import FileReportStore
from clinic_rag.adapters.storage.clock import SystemClock
from clinic_rag.application.experiments.gate import ExperimentGate
from clinic_rag.application.experiments.report import ExperimentResult
from clinic_rag.application.experiments.runner import (
    ExperimentRunner,
    ExperimentRuntime,
    ProgressUpdate,
)
from clinic_rag.application.experiments.spec import ExperimentSpec, build_experiment_spec
from clinic_rag.bootstrap import build_container
from clinic_rag.config import Settings
from clinic_rag.domain.errors import ClinicRagError

console = Console(width=200)
SAMPLE_DATA = Path(clinic_rag.__file__).parent / "sample_data"
DEFAULT_BASELINE = Path("evals/results/experiments.fake.json")
DEFAULT_DOCS = Path("docs/EXPERIMENTS.md")
DEFAULT_ASSETS = Path("docs/assets/experiments")
DEFAULT_REAL = Path("evals/results/experiments.real.json")
DEFAULT_REAL_ASSETS = Path("docs/assets/experiments-real")
DEFAULT_PRESET = "default"
TOP_ROWS = 10

experiment_app = typer.Typer(
    help="Run a chunking/analyzer/retrieval grid, render the report or check the gate.",
)


@experiment_app.command("run")
def experiment_run(  # noqa: PLR0913, PLR0917 - CLI surface
    ctx: typer.Context,
    spec_path: Annotated[
        Path | None,
        typer.Argument(help="Explicit YAML spec (overrides --preset)."),
    ] = None,
    preset: Annotated[
        str,
        typer.Option("--preset", help="Bundled preset: default, analyzer or quick."),
    ] = DEFAULT_PRESET,
    fake: Annotated[
        bool,
        typer.Option(
            "--fake",
            help="Force deterministic fake models even without the global flag.",
        ),
    ] = False,
    embeddings: Annotated[
        str | None,
        typer.Option("--embeddings", help="Override the embeddings provider (fake|ollama|openai)."),
    ] = None,
    reranker: Annotated[
        str | None,
        typer.Option("--reranker", help="Override the reranker (none|fake|onnx)."),
    ] = None,
    out: Annotated[
        Path | None,
        typer.Option("--out", help="Output directory for experiment.json and charts."),
    ] = None,
    compare: Annotated[
        Path | None,
        typer.Option("--compare", help="Committed baseline JSON to gate against."),
    ] = None,
    max_drop: Annotated[
        float,
        typer.Option("--max-drop", help="Allowed absolute nDCG/recall drop."),
    ] = 0.01,
    refresh_baseline: Annotated[
        bool,
        typer.Option("--refresh-baseline", help="Rewrite the baseline from this run."),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the full result as a single JSON document."),
    ] = False,
) -> None:
    """Evaluate every grid cell over ephemeral indexes."""
    settings = current_settings(ctx)
    repo = YamlDatasetRepository(SAMPLE_DATA)
    store = FileReportStore()
    try:
        raw = repo.load_experiment_spec(str(spec_path) if spec_path is not None else preset)
        spec = _with_model_overrides(raw, embeddings=embeddings, reranker=reranker)
        effective = settings.model_copy(update={"fake": settings.fake or fake})
        runner = ExperimentRunner(
            runtime_factory=_runtime_factory(),
            dataset_repository=repo,
            corpus_root=SAMPLE_DATA,
            settings=effective,
            clock=SystemClock(),
            ids=UlidLikeIds(),
        )
        result = runner.run(
            spec,
            profile="fake" if effective.fake else "real",
            progress_cb=None if json_output else _progress_printer(),
        )
        info = collect_environment(
            effective,
            profile="fake" if effective.fake else "real",
            judge=effective.judge,
            reranker=spec.models.reranker,
        )
        result = result.model_copy(
            update={
                "environment": result.environment.model_copy(
                    update={
                        "os": info.os,
                        "cpu": info.cpu,
                        "gpu": info.gpu,
                        "ollama_url": info.ollama_url,
                        "ollama_version": info.ollama_version,
                        "judge": info.judge,
                        "model_digests": info.model_digests,
                    }
                )
            }
        )
    except ClinicRagError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc

    target = out or (effective.data_dir / "runs" / result.run_id)
    store.write_json(target / "experiment.json", result)
    charts = target / "charts"
    charts.mkdir(parents=True, exist_ok=True)
    for name, content in render_experiment_assets(result).items():
        (charts / name).write_text(content, encoding="utf-8")

    if json_output:
        typer.echo(json.dumps(result.model_dump(mode="json"), ensure_ascii=False))
    else:
        _print_run_summary(result)
        typer.echo(f"report: {target / 'experiment.json'}")

    if refresh_baseline:
        baseline_path = compare or DEFAULT_BASELINE
        store.write_json(baseline_path, result)
        typer.echo(f"baseline refreshed: {baseline_path}")
        raise typer.Exit(0)
    if compare is not None:
        baseline = ExperimentResult.model_validate(store.read(compare))
        outcome = ExperimentGate(max_drop=max_drop).check(result, baseline)
        if not outcome.ok:
            for failure in outcome.failures:
                typer.echo(f"gate: {failure}", err=True)
            raise typer.Exit(outcome.exit_code)
        typer.echo("gate: ok")
    raise typer.Exit(0)


@experiment_app.command("report")
def experiment_report(  # noqa: PLR0913, PLR0917 - CLI surface
    path: Annotated[Path, typer.Argument(help="experiment.json to render.")],
    write: Annotated[
        Path | None,
        typer.Option("--write", help="Write the Markdown report to this path."),
    ] = None,
    check: Annotated[
        bool,
        typer.Option("--check", help="Fail if the committed report or charts drift."),
    ] = False,
    section: Annotated[
        str | None,
        typer.Option("--section", help="Table label: fake or real."),
    ] = None,
    docs: Annotated[
        Path,
        typer.Option("--docs", help="Markdown path checked by --check."),
    ] = DEFAULT_DOCS,
    assets_dir: Annotated[
        Path,
        typer.Option("--assets-dir", help="Directory for the SVG charts."),
    ] = DEFAULT_ASSETS,
    real: Annotated[
        Path,
        typer.Option("--real", help="Committed real-model result to embed."),
    ] = DEFAULT_REAL,
    real_assets_dir: Annotated[
        Path,
        typer.Option("--real-assets-dir", help="Directory for the real-model SVG charts."),
    ] = DEFAULT_REAL_ASSETS,
) -> None:
    """Render or drift-check docs/EXPERIMENTS.md from a committed result."""
    store = FileReportStore()
    try:
        result = ExperimentResult.model_validate(store.read(path))
        real_result = (
            ExperimentResult.model_validate(store.read(real))
            if result.profile == "fake" and real.exists()
            else None
        )
    except (ClinicRagError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    label = section or result.profile
    if label not in {"fake", "real"}:
        typer.echo(f"error: invalid section {label!r}", err=True)
        raise typer.Exit(2)
    if check:
        changed, _ = write_experiment_docs(
            result,
            docs,
            section=label,
            assets_dir=assets_dir,
            check=True,
            real=real_result,
            real_assets_dir=real_assets_dir,
        )
        if changed:
            typer.echo(
                f"error: {docs} is out of date; run experiment report --write {docs}",
                err=True,
            )
            raise typer.Exit(4)
        typer.echo(f"{docs} up to date")
        raise typer.Exit(0)
    if write is None:
        typer.echo("error: pass --write PATH or --check", err=True)
        raise typer.Exit(2)
    write_experiment_docs(
        result,
        write,
        section=label,
        assets_dir=assets_dir,
        real=real_result,
        real_assets_dir=real_assets_dir,
    )
    typer.echo(f"wrote {write} and {len(render_experiment_assets(result))} charts")
    raise typer.Exit(0)


@experiment_app.command("list")
def experiment_list(
    ctx: typer.Context,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print a single JSON document."),
    ] = False,
) -> None:
    """List experiment runs stored under the data directory."""
    settings = current_settings(ctx)
    store = FileReportStore()
    runs: list[ExperimentResult] = []
    root = settings.data_dir / "runs"
    if root.exists():
        for path in sorted(root.glob("*/experiment.json")):
            try:
                runs.append(ExperimentResult.model_validate(store.read(path)))
            except (ClinicRagError, ValueError):
                continue
    if json_output:
        payload = [
            {
                "run_id": result.run_id,
                "ts": result.ts,
                "profile": result.profile,
                "name": result.spec.name,
                "best": result.best.run_id,
                "value": result.best.value,
            }
            for result in runs
        ]
        typer.echo(json.dumps({"items": payload, "total": len(payload)}, ensure_ascii=False))
        raise typer.Exit(0)
    table = Table("Corrida", "Fecha", "Perfil", "Spec", "Mejor configuración", "nDCG")
    for result in runs:
        table.add_row(
            result.run_id,
            result.ts,
            result.profile,
            result.spec.name,
            result.best.run_id,
            f"{result.best.value:.4f}",
        )
    console.print(table, crop=False)
    typer.echo(f"runs: {len(runs)}")
    raise typer.Exit(0)


def register(app: typer.Typer) -> None:
    """Register the ``experiment`` command group on the root app."""
    app.add_typer(experiment_app, name="experiment")


def _runtime_factory() -> Callable[[Settings], ExperimentRuntime]:
    return cast(Callable[[Settings], ExperimentRuntime], build_container)


def _with_model_overrides(
    spec: ExperimentSpec, *, embeddings: str | None, reranker: str | None
) -> ExperimentSpec:
    updates: dict[str, Any] = {}
    if embeddings is not None:
        updates["embeddings"] = embeddings
    if reranker is not None:
        updates["reranker"] = reranker
    if not updates:
        return spec
    models = spec.models.model_copy(update=updates)
    return build_experiment_spec(
        {
            "schema": spec.schema_version,
            "name": spec.name,
            "dataset": spec.dataset,
            "categories": list(spec.categories),
            "corpus": list(spec.corpus),
            "models": models.model_dump(),
            "selection_metric": spec.selection_metric,
            "reference_k": spec.reference_k,
            "grid": {
                "chunking": list(spec.grid.chunking),
                "analyzer": list(spec.grid.analyzer),
                "retrieval": list(spec.grid.retrieval),
                "rerank": list(spec.grid.rerank),
                "k": list(spec.grid.k),
            },
        }
    )


def _progress_printer() -> Callable[[ProgressUpdate], None]:
    progress = Progress(
        SpinnerColumn(),
        TextColumn("{task.description}"),
        TimeElapsedColumn(),
        console=Console(width=200),
    )
    task_id = progress.add_task("experiment", total=1)
    progress.start()

    def update(event: ProgressUpdate) -> None:
        progress.update(
            task_id,
            completed=event.completed,
            total=event.total,
            description=event.message,
        )
        if event.completed >= event.total:
            progress.stop()

    return update


def _print_run_summary(result: ExperimentResult) -> None:
    table = Table(
        "Chunking", "Analizador", "Recuperación", "Rerank", "k", "nDCG@k", "MRR@10", "p50 ms"
    )
    ordered = sorted(
        result.runs,
        key=lambda run: (-run.ndcg().mean, -run.metric("mrr@10").mean, run.latency_ms.p50),
    )
    for run in ordered[:TOP_ROWS]:
        table.add_row(
            run.chunking,
            run.analyzer,
            run.retrieval,
            "sí" if run.rerank else "no",
            str(run.k),
            f"{run.ndcg().mean:.4f}",
            f"{run.metric('mrr@10').mean:.4f}",
            f"{run.latency_ms.p50:.1f}",
        )
    console.print(table, crop=False)
    typer.echo(
        f"recommended: {result.best.run_id} · {result.best.metric}={result.best.value:.4f} "
        f"· runs {len(result.runs)} · indexes {len(result.index_variants)}"
    )


__all__ = ["experiment_app", "register"]
