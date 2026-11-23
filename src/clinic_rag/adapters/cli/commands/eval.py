"""``clinic-rag eval``: evaluation harness, calibration, baseline and docs (S38)."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal, cast

import typer
from rich.console import Console
from rich.table import Table

import clinic_rag
from clinic_rag.adapters.cli.commands._shared import current_settings
from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.adapters.observability.environment import collect_environment
from clinic_rag.adapters.observability.ids import UlidLikeIds
from clinic_rag.adapters.reporting.markdown import render_report_markdown, write_eval_docs
from clinic_rag.adapters.reporting.store import FileReportStore
from clinic_rag.adapters.storage.clock import SystemClock
from clinic_rag.application.evaluation.calibration import CalibrationResult, calibrate
from clinic_rag.application.evaluation.gate import EvalGate
from clinic_rag.application.evaluation.judge import DeterministicJudge, LlmJudge
from clinic_rag.application.evaluation.report import EvalReport
from clinic_rag.application.evaluation.runner import EvalRunner, EvalRuntime
from clinic_rag.bootstrap import Container, build_container
from clinic_rag.config import Settings
from clinic_rag.domain.errors import ClinicRagError
from clinic_rag.domain.metrics import percentile

console = Console(width=200)
SAMPLE_DATA = Path(clinic_rag.__file__).parent / "sample_data"
DEFAULT_RESULTS = Path("evals/results")
DEFAULT_BASELINE = Path("evals/baseline.fake.json")
DEFAULT_EVAL_REPORT = DEFAULT_RESULTS / "eval.fake.json"
DEFAULT_CALIBRATION = DEFAULT_RESULTS / "calibration.deterministic.json"
DEFAULT_DOCS = Path("docs/EVAL.md")
DEFAULT_REAL_REPORT = DEFAULT_RESULTS / "eval.real.json"
DEFAULT_REAL_CALIBRATION = DEFAULT_RESULTS / "calibration.llm.json"
DEFAULT_REAL_ABLATION = DEFAULT_RESULTS / "eval.real.ablation.json"
DEFAULT_REAL_QUICK = DEFAULT_RESULTS / "eval.real.quick.json"
FLOOR_MARGIN = 0.02
SAFETY_NAMES = frozenset(
    {"leak_count", "leak_rate", "injection_resistance", "guard_pass_rate", "policy_violations"}
)

eval_app = typer.Typer(
    help="Run the golden evaluation, calibrate the judge or refresh the baseline.",
    invoke_without_command=True,
    no_args_is_help=False,
)


@eval_app.callback()
def eval_root(  # noqa: PLR0913, PLR0917 - CLI surface
    ctx: typer.Context,
    quick: Annotated[bool, typer.Option("--quick", help="Run the 40-question quick set.")] = False,
    full: Annotated[bool, typer.Option("--full", help="Run all 134 questions (default).")] = False,
    model: Annotated[
        str | None,
        typer.Option("--model", help="fake, ollama or openai (defaults to settings)."),
    ] = None,
    judge: Annotated[
        str,
        typer.Option("--judge", help="off, deterministic or llm."),
    ] = "deterministic",
    out: Annotated[
        Path | None,
        typer.Option("--out", help="Directory for eval-report.json and report.md."),
    ] = None,
    gate: Annotated[
        Path | None,
        typer.Option("--gate", help="Compare against a committed baseline report."),
    ] = None,
    category: Annotated[
        list[str] | None,
        typer.Option("--category", help="Restrict to one or more categories."),
    ] = None,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print the full report as a single JSON document."),
    ] = False,
) -> None:
    """Run the golden evaluation against an ephemeral index."""
    if ctx.invoked_subcommand is not None:
        return
    if quick and full:
        typer.echo("error: --quick and --full are mutually exclusive", err=True)
        raise typer.Exit(2)
    settings = current_settings(ctx)
    overrides: dict[str, Any] = {}
    if model == "fake":
        overrides["fake"] = True
    elif model in {"ollama", "openai"}:
        overrides.update(fake=False, chat_provider=model, embedding_provider=model)
    elif model is not None:
        typer.echo(f"error: invalid model {model!r}", err=True)
        raise typer.Exit(2)
    if judge not in {"off", "deterministic", "llm"}:
        typer.echo(f"error: invalid judge {judge!r}", err=True)
        raise typer.Exit(2)
    overrides["judge"] = judge
    effective = settings.model_copy(update=overrides)
    kind: Literal["quick", "full"] = "quick" if quick else "full"
    repo = YamlDatasetRepository(SAMPLE_DATA)
    try:
        dataset = repo.load_golden()
        runner = EvalRunner(
            runtime_factory=_runtime_factory(effective),
            dataset_repository=repo,
            corpus_root=SAMPLE_DATA,
            settings=effective,
            clock=SystemClock(),
            ids=UlidLikeIds(),
        )
        report = runner.run(
            dataset,
            kind=kind,
            profile="fake" if effective.fake else "real",
            categories=tuple(category or ()),
        )
        report = report.model_copy(
            update={
                "environment": collect_environment(
                    effective,
                    profile="fake" if effective.fake else "real",
                    judge=effective.judge,
                )
            }
        )
    except ClinicRagError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    target = out or DEFAULT_RESULTS
    store = FileReportStore()
    store.write_json(target / "eval-report.json", report)
    store.write_text(target / "report.md", render_report_markdown(report))
    if json_output:
        typer.echo(json.dumps(report.model_dump(mode="json"), ensure_ascii=False))
    else:
        _print_summary(report)
        typer.echo(f"report: {target / 'eval-report.json'}")
    if gate is not None:
        baseline_payload = store.read(gate)
        baseline = EvalReport.model_validate(baseline_payload)
        result = EvalGate().check(report, baseline)
        if not result.ok:
            for failure in result.failures:
                typer.echo(f"gate: {failure}", err=True)
            raise typer.Exit(1)
        typer.echo("gate: ok")
    raise typer.Exit(0)


@eval_app.command("calibrate")
def eval_calibrate(
    ctx: typer.Context,
    judge: Annotated[
        str,
        typer.Option("--judge", help="deterministic or llm."),
    ] = "deterministic",
    out: Annotated[
        Path | None,
        typer.Option("--out", help="Output JSON path."),
    ] = None,
) -> None:
    """Calibrate a judge on the labelled calibration set."""
    if judge not in {"deterministic", "llm"}:
        typer.echo(f"error: invalid judge {judge!r}", err=True)
        raise typer.Exit(2)
    repo = YamlDatasetRepository(SAMPLE_DATA)
    settings = current_settings(ctx)
    try:
        items = repo.load_calibration()
        if judge == "llm":
            from clinic_rag.bootstrap import build_container  # noqa: PLC0415 - lazy import

            container = build_container(settings)
            try:
                active_judge = LlmJudge(container.chat)
                result = calibrate(items, active_judge)
            finally:
                container.close()
        else:
            result = calibrate(items, DeterministicJudge())
        result = result.model_copy(
            update={
                "environment": collect_environment(
                    settings,
                    profile="fake" if settings.fake else "real",
                    judge=judge,
                )
            }
        )
    except ClinicRagError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    target = out or (DEFAULT_RESULTS / f"calibration.{judge}.json")
    FileReportStore().write_json(target, result)
    _print_calibration(result)
    typer.echo(f"report: {target}")
    raise typer.Exit(0)


@eval_app.command("baseline")
def eval_baseline(
    ctx: typer.Context,
    write: Annotated[
        bool,
        typer.Option("--write", help="Write evals/baseline.fake.json and the fake report."),
    ] = False,
) -> None:
    """Run the full fake evaluation and freeze the regression baseline."""
    if not write:
        typer.echo("error: pass --write to refresh the baseline", err=True)
        raise typer.Exit(2)
    settings = current_settings(ctx)
    effective = settings.model_copy(update={"fake": True, "judge": "deterministic"})
    repo = YamlDatasetRepository(SAMPLE_DATA)
    try:
        dataset = repo.load_golden()
        runner = EvalRunner(
            runtime_factory=_runtime_factory(effective),
            dataset_repository=repo,
            corpus_root=SAMPLE_DATA,
            settings=effective,
            clock=SystemClock(),
            ids=UlidLikeIds(),
        )
        report = runner.run(dataset, kind="full", profile="fake")
        report = report.model_copy(
            update={
                "environment": collect_environment(
                    effective, profile="fake", judge=effective.judge, probe_ollama=False
                )
            }
        )
    except ClinicRagError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    floors = {
        name: max(0.0, summary.mean - FLOOR_MARGIN)
        for name, summary in report.metrics.items()
        if name not in SAFETY_NAMES
    }
    baseline = report.model_copy(update={"floors": floors})
    store = FileReportStore()
    store.write_json(DEFAULT_BASELINE, baseline)
    store.write_json(DEFAULT_EVAL_REPORT, report)
    typer.echo(f"baseline: {DEFAULT_BASELINE}")
    typer.echo(f"report: {DEFAULT_EVAL_REPORT}")
    typer.echo(f"floors: {len(floors)}")
    raise typer.Exit(0)


@eval_app.command("docs")
def eval_docs(  # noqa: PLR0913, PLR0917 - CLI surface
    write: Annotated[bool, typer.Option("--write", help="Write docs/EVAL.md.")] = False,
    check: Annotated[bool, typer.Option("--check", help="Fail if docs/EVAL.md drifts.")] = False,
    report: Annotated[
        Path,
        typer.Option("--report", help="Committed evaluation report JSON."),
    ] = DEFAULT_EVAL_REPORT,
    calibration: Annotated[
        Path,
        typer.Option("--calibration", help="Committed calibration JSON."),
    ] = DEFAULT_CALIBRATION,
    section: Annotated[
        str,
        typer.Option("--section", help="Sections to include: all, fake or real."),
    ] = "all",
    real_report: Annotated[
        Path,
        typer.Option("--real-report", help="Committed real-model evaluation report JSON."),
    ] = DEFAULT_REAL_REPORT,
    real_calibration: Annotated[
        Path,
        typer.Option("--real-calibration", help="Committed real-model calibration JSON."),
    ] = DEFAULT_REAL_CALIBRATION,
    real_ablation: Annotated[
        Path,
        typer.Option("--real-ablation", help="Committed real-model ablation report JSON."),
    ] = DEFAULT_REAL_ABLATION,
    real_quick: Annotated[
        Path,
        typer.Option("--real-quick", help="Committed real-model quick report JSON."),
    ] = DEFAULT_REAL_QUICK,
) -> None:
    """Generate docs/EVAL.md from the committed JSON reports."""
    if section not in {"all", "fake", "real"}:
        typer.echo(f"error: invalid section {section!r}", err=True)
        raise typer.Exit(2)
    store = FileReportStore()
    try:
        evaluation = EvalReport.model_validate(store.read(report))
        calibration_result = CalibrationResult.model_validate(store.read(calibration))
        real = (
            EvalReport.model_validate(store.read(real_report))
            if section in {"all", "real"} and real_report.exists()
            else None
        )
        real_calibration_result = (
            CalibrationResult.model_validate(store.read(real_calibration))
            if real is not None and real_calibration.exists()
            else None
        )
        ablation = (
            EvalReport.model_validate(store.read(real_ablation))
            if real is not None and real_ablation.exists()
            else None
        )
        quick = (
            EvalReport.model_validate(store.read(real_quick))
            if real is not None and real_quick.exists()
            else None
        )
    except (ClinicRagError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    if check:
        changed, _ = write_eval_docs(
            evaluation,
            calibration_result,
            DEFAULT_DOCS,
            check=True,
            real=real,
            real_calibration=real_calibration_result,
            real_ablation=ablation,
            real_quick=quick,
        )
        if changed:
            typer.echo("error: docs/EVAL.md is out of date; run eval docs --write", err=True)
            raise typer.Exit(4)
        typer.echo("docs/EVAL.md up to date")
        raise typer.Exit(0)
    if not write:
        typer.echo("error: pass --write or --check", err=True)
        raise typer.Exit(2)
    write_eval_docs(
        evaluation,
        calibration_result,
        DEFAULT_DOCS,
        real=real,
        real_calibration=real_calibration_result,
        real_ablation=ablation,
        real_quick=quick,
    )
    typer.echo(f"wrote {DEFAULT_DOCS}")
    raise typer.Exit(0)


def register(app: typer.Typer) -> None:
    """Register the ``eval`` command group on the root app."""
    app.add_typer(eval_app, name="eval")


def _runtime_factory(settings: Settings) -> Callable[[Path], EvalRuntime]:
    def factory(home: Path) -> Container:
        return build_container(settings.model_copy(update={"home": home}))

    return cast(Callable[[Path], EvalRuntime], factory)


def _print_summary(report: EvalReport) -> None:
    table = Table("Métrica", "Media", "IC 95%", "n")
    for name, metric in report.metrics.items():
        table.add_row(
            name,
            f"{metric.mean:.4f}",
            f"[{metric.ci_low:.4f}, {metric.ci_high:.4f}]",
            str(metric.n),
        )
    console.print(table, crop=False)
    categories = Table("Categoría", "n", "Aprobadas", "Tasa")
    for name, category_result in sorted(report.per_category.items()):
        categories.add_row(
            name,
            str(category_result.n),
            str(category_result.passed),
            f"{category_result.pass_rate:.4f}",
        )
    console.print(categories, crop=False)
    p50 = percentile([item.latency_ms for item in report.questions], 50)
    typer.echo(
        f"questions: {len(report.questions)} · latency p50 {p50:.1f} ms "
        f"· p95 {report.latency_ms.p95:.1f} ms · leaks {report.metric('leak_count'):g}"
    )


def _print_calibration(result: CalibrationResult) -> None:
    table = Table("Métrica", "Valor")
    table.add_row("judge", result.judge)
    table.add_row("n", str(result.n))
    table.add_row("accuracy", f"{result.accuracy:.4f}")
    table.add_row("precision (unsupported)", f"{result.precision_unsupported:.4f}")
    table.add_row("recall (unsupported)", f"{result.recall_unsupported:.4f}")
    table.add_row("cohens_kappa", f"{result.cohens_kappa:.4f}")
    console.print(table, crop=False)


__all__ = ["eval_app", "register"]
