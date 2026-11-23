"""Experiment results, best configuration, factor effects and Spanish report.

The JSON contract is ``clinic_rag.experiment/v1`` (D28). Reports are generated
from the committed JSON so ``docs/EXPERIMENTS.md`` and its SVG charts can be
drift-checked; nothing in this module touches the filesystem itself.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Literal

from pydantic import Field

from clinic_rag.application.evaluation.dataset import Dataset
from clinic_rag.application.evaluation.report import LatencyResult, MetricSummary
from clinic_rag.application.experiments.spec import ExperimentSpec
from clinic_rag.domain.models import DomainModel

EXPERIMENT_SCHEMA = "clinic_rag.experiment/v1"
FACTORS: tuple[str, ...] = ("chunking", "analyzer", "retrieval", "rerank", "k")
CHART_FACTORS: tuple[str, ...] = ("chunking", "analyzer", "retrieval", "rerank", "k")
MIN_FACTOR_LEVELS = 2


class ExperimentDataset(DomainModel):
    """Identity and hash of the golden dataset used by the grid."""

    name: str
    version: int
    sha256: str
    n: int


class IndexVariant(DomainModel):
    """One ephemeral index built for a (chunking, analyzer, embedder) triple."""

    chunking: str
    analyzer: str
    embedder: str
    profile: str
    n_documents: int
    n_chunks: int


class ExperimentEnvironment(DomainModel):
    """Portable description of where the run was measured (no home paths)."""

    profile: Literal["fake", "real"]
    python: str
    platform: str
    created_at: str
    embeddings: str
    reranker: str
    vector_backend: str


class ExperimentRun(DomainModel):
    """One grid cell with retrieval metrics and CIs."""

    id: str
    chunking: str
    analyzer: str
    retrieval: str
    rerank: bool
    k: int
    questions: int
    metrics: dict[str, MetricSummary]
    per_category: dict[str, dict[str, MetricSummary]] = Field(default_factory=dict)
    latency_ms: LatencyResult

    def metric(self, name: str) -> MetricSummary:
        """Return one metric summary or raise ``KeyError``."""
        return self.metrics[name]

    def ndcg(self) -> MetricSummary:
        """Return this run's nDCG summary at its own ``k``."""
        return self.metrics[f"ndcg@{self.k}"]

    def recall(self) -> MetricSummary:
        """Return this run's recall summary at its own ``k``."""
        return self.metrics[f"recall@{self.k}"]


class BestRun(DomainModel):
    """The recommended configuration at the reference depth."""

    reference_k: int
    run_id: str
    metric: str
    value: float


class ExperimentResult(DomainModel):
    """The full ``experiment.json`` document."""

    schema_version: str = EXPERIMENT_SCHEMA
    run_id: str
    ts: str
    profile: Literal["fake", "real"] = "fake"
    spec: ExperimentSpec
    environment: ExperimentEnvironment
    dataset: ExperimentDataset
    index_variants: list[IndexVariant] = Field(default_factory=list)
    runs: list[ExperimentRun] = Field(default_factory=list)
    best: BestRun
    factor_effects: dict[str, dict[str, float]] = Field(default_factory=dict)

    def run(self, run_id: str) -> ExperimentRun:
        """Return one run by id."""
        for item in self.runs:
            if item.id == run_id:
                return item
        raise KeyError(run_id)

    def best_run(self) -> ExperimentRun:
        """Return the recommended run."""
        return self.run(self.best.run_id)


def dataset_info(dataset: Dataset) -> ExperimentDataset:
    """Build the experiment dataset block from an evaluation ``Dataset``."""
    return ExperimentDataset(
        name=dataset.name,
        version=dataset.version,
        sha256=dataset.sha256,
        n=len(dataset.questions),
    )


def select_best(
    runs: Sequence[ExperimentRun],
    *,
    reference_k: int,
    metric: str = "ndcg",
) -> BestRun:
    """Return the best reference-k run (nDCG, then MRR, then lower p50)."""
    key = f"{metric}@{reference_k}"
    candidates = [run for run in runs if run.k == reference_k and key in run.metrics]
    if not candidates:
        raise ValueError(f"no run at reference_k={reference_k}")
    winner = min(
        candidates,
        key=lambda run: (
            -run.metrics[key].mean,
            -run.metrics["mrr@10"].mean,
            run.latency_ms.p50,
            run.id,
        ),
    )
    return BestRun(
        reference_k=reference_k,
        run_id=winner.id,
        metric=key,
        value=winner.metrics[key].mean,
    )


def compute_factor_effects(
    runs: Sequence[ExperimentRun],
    *,
    reference_k: int,
) -> dict[str, dict[str, float]]:
    """Return marginal mean nDCG per factor level.

    Non-``k`` factors use the reference depth only, so their effect is not
    confounded by depth. The ``k`` factor uses each run's nDCG at its own depth
    (``ndcg@k``) because all runs at ``reference_k`` share one level.
    """
    effects: dict[str, dict[str, float]] = {}
    at_reference = [run for run in runs if run.k == reference_k]
    for factor in ("chunking", "analyzer", "retrieval", "rerank"):
        buckets: dict[str, list[float]] = {}
        for run in at_reference:
            level = _level(run, factor)
            buckets.setdefault(level, []).append(run.ndcg().mean)
        effects[factor] = {
            level: round(sum(values) / len(values), 6) for level, values in buckets.items()
        }
    k_buckets: dict[str, list[float]] = {}
    for run in runs:
        k_buckets.setdefault(str(run.k), []).append(run.ndcg().mean)
    effects["k"] = {
        level: round(sum(values) / len(values), 6) for level, values in k_buckets.items()
    }
    return effects


def _level(run: ExperimentRun, factor: str) -> str:
    value = getattr(run, factor)
    return str(int(value)) if isinstance(value, bool) else str(value)


# --------------------------------------------------------------------- report
def render_experiment_markdown(
    result: ExperimentResult,
    *,
    section: str = "fake",
    assets_prefix: str = "assets/experiments",
) -> str:
    """Render the Spanish ``docs/EXPERIMENTS.md`` content (drift-checked)."""
    label = "CI (modelos fake)" if section == "fake" else "Modelos reales"
    best = result.best_run()
    best_summary = best.metrics[result.best.metric]
    lines = [
        "# Experimentos",
        "",
        "Este documento se genera con "
        "`clinic-rag experiment report evals/results/experiments.fake.json "
        "--write docs/EXPERIMENTS.md --section fake` a partir del JSON comprometido. "
        "No se edita a mano: la prueba de drift falla si el contenido no coincide.",
        "",
        "## Resumen",
        "",
        f"- Corrida: `{result.run_id}` ({result.ts}).",
        f"- Conjunto dorado: `{result.dataset.name}` v{result.dataset.version}, "
        f"n = {result.dataset.n}, sha256 `{result.dataset.sha256}`.",
        f"- Configuración recomendada: **{best.id}**.",
        f"- {result.best.metric} = {result.best.value:.4f} "
        f"[{best_summary.ci_low:.4f}, {best_summary.ci_high:.4f}].",
        f"- Perfil de modelos: **{label}**; recuperación evaluada sin generación.",
        "",
        "## Parámetros",
        "",
        f"- Spec: `{result.spec.name}`; métrica de selección: "
        f"`{result.spec.selection_metric}`; k de referencia: {result.spec.reference_k}.",
        f"- Categorías: {', '.join(result.spec.categories)}.",
        f"- Corpus: {', '.join(result.spec.corpus)}.",
        f"- Embeddings: `{result.spec.models.embeddings}`; "
        f"reranker: `{result.spec.models.reranker}`.",
        f"- Celdas de la grilla: {len(result.runs)}; índices efímeros: "
        f"{len(result.index_variants)}.",
        f"- Entorno: Python {result.environment.python}, "
        f"{result.environment.platform}, backend vectorial "
        f"`{result.environment.vector_backend}`, fecha {result.environment.created_at}.",
        "",
        "### Índices efímeros",
        "",
        "| Chunking | Analizador | Embedder | Documentos | Fragmentos |",
        "|---|---|---|---:|---:|",
    ]
    for variant in result.index_variants:
        lines.append(
            f"| {variant.chunking} | {variant.analyzer} | {variant.embedder} | "
            f"{variant.n_documents} | {variant.n_chunks} |"
        )
    lines.extend(
        [
            "",
            f"## Comparación — {label}",
            "",
            "Top 15 por nDCG@k de cada corrida (las métricas de recuperación usan las "
            "unidades de evidencia del conjunto dorado; los intervalos son bootstrap "
            "percentil del 95%, 1 000 remuestreos, semilla `20261122`).",
            "",
            "| # | Chunking | Analizador | Recuperación | Rerank | k | nDCG@k | "
            "Recall@k | MRR@10 | Prec. contexto@k | p50 ms |",
            "|---:|---|---|---|---|---:|---|---|---|---|---:|",
        ]
    )
    for position, run in enumerate(_sorted_runs(result.runs)[:15], start=1):
        ndcg = run.ndcg()
        recall = run.recall()
        lines.append(
            f"| {position} | {run.chunking} | {run.analyzer} | {run.retrieval} | "
            f"{'sí' if run.rerank else 'no'} | {run.k} | "
            f"{ndcg.mean:.4f} [{ndcg.ci_low:.4f}, {ndcg.ci_high:.4f}] | "
            f"{recall.mean:.4f} | {run.metric('mrr@10').mean:.4f} | "
            f"{run.metric(f'context_precision@{run.k}').mean:.4f} | "
            f"{run.latency_ms.p50:.1f} |"
        )
    lines.extend(["", "## Efectos por factor", ""])
    for factor in CHART_FACTORS:
        if factor not in result.factor_effects:
            continue
        lines.append(f"![Efecto de {factor}]({assets_prefix}/factor-{factor}.svg)")
        lines.append("")
    lines.extend(
        [
            f"![nDCG@{result.spec.reference_k} por chunking y modo]"
            f"({assets_prefix}/ndcg-by-chunking.svg)",
            "",
            "| Factor | Nivel | nDCG medio |",
            "|---|---|---:|",
        ]
    )
    for factor in CHART_FACTORS:
        for level, value in result.factor_effects.get(factor, {}).items():
            lines.append(f"| {factor} | {level} | {value:.4f} |")
    lines.extend(["", "## Hallazgos", ""])
    lines.extend(f"- {finding}" for finding in findings(result))
    lines.extend(
        [
            "",
            "## Limitaciones",
            "",
            "- Solo se evalúa recuperación; la calidad de generación se mide en `docs/EVAL.md`.",
            "- Los modelos fake son heurísticos y están ajustados sobre el mismo conjunto: "
            "estas cifras miden regresiones del pipeline, no calidad del producto.",
            f"- El conjunto sintético tiene n = {result.dataset.n} preguntas "
            f"({result.runs[0].questions if result.runs else 0} con evidencia en las "
            "categorías seleccionadas); los intervalos son anchos.",
            "- La base de conocimiento sintética ronda los 100-150 fragmentos.",
            "- Las mediciones de latencia provienen de una sola máquina.",
            "",
            "> Clínica ficticia con datos sintéticos — demostración de portafolio.",
            "",
        ]
    )
    return "\n".join(lines)


def findings(result: ExperimentResult) -> list[str]:
    """Return deterministic Spanish findings comparing factor levels."""
    reference = result.spec.reference_k
    at_reference = [run for run in result.runs if run.k == reference]
    if not at_reference:
        return ["No hay corridas en la profundidad de referencia."]
    lines: list[str] = []
    lines.extend(_compare_factor(result, "retrieval", at_reference, "modo de recuperación"))
    lines.extend(_compare_factor(result, "rerank", at_reference, "reranker"))
    lines.extend(_compare_factor(result, "chunking", at_reference, "chunking"))
    analyzers = result.factor_effects.get("analyzer", {})
    if len(analyzers) > 1:
        level, value = max(analyzers.items(), key=lambda item: item[1])
        lines.append(
            f"El analizador `{level}` obtuvo el mayor nDCG@{reference} marginal "
            f"({value:.4f}) en esta ablación."
        )
    distances = result.factor_effects.get("k", {})
    if len(distances) > 1:
        level, value = max(distances.items(), key=lambda item: item[1])
        lines.append(
            f"La profundidad k={level} maximizó el nDCG@k medio ({value:.4f}); k no se "
            "compara con intervalos porque cada nivel usa su propio k."
        )
    return lines


def _compare_factor(
    result: ExperimentResult,
    factor: str,
    runs: Sequence[ExperimentRun],
    label: str,
) -> list[str]:
    levels = sorted(result.factor_effects.get(factor, {}))
    if len(levels) < MIN_FACTOR_LEVELS:
        return []
    ranked = sorted(levels, key=lambda level: result.factor_effects[factor][level], reverse=True)
    best, runner_up = ranked[0], ranked[1]
    ranges = _level_ranges(runs, factor)
    best_range = ranges.get(best)
    other_range = ranges.get(runner_up)
    if best_range is None or other_range is None:
        return []
    overlap = best_range[1] >= other_range[0] and other_range[1] >= best_range[0]
    relation = "se solapan" if overlap else "no se solapan"
    return [
        f"En {label}, `{best}` lidera el nDCG@{result.spec.reference_k} marginal "
        f"({result.factor_effects[factor][best]:.4f}) frente a `{runner_up}` "
        f"({result.factor_effects[factor][runner_up]:.4f}); los intervalos {relation}."
    ]


def _level_ranges(runs: Iterable[ExperimentRun], factor: str) -> dict[str, tuple[float, float]]:
    buckets: dict[str, list[tuple[float, float]]] = {}
    for run in runs:
        summary = run.ndcg()
        buckets.setdefault(_level(run, factor), []).append((summary.ci_low, summary.ci_high))
    return {
        level: (min(low for low, _ in values), max(high for _, high in values))
        for level, values in buckets.items()
    }


def _sorted_runs(runs: Sequence[ExperimentRun]) -> list[ExperimentRun]:
    return sorted(
        runs,
        key=lambda run: (
            -run.ndcg().mean,
            -run.metric("mrr@10").mean,
            run.latency_ms.p50,
            run.id,
        ),
    )


__all__ = [
    "CHART_FACTORS",
    "EXPERIMENT_SCHEMA",
    "FACTORS",
    "BestRun",
    "ExperimentDataset",
    "ExperimentEnvironment",
    "ExperimentResult",
    "ExperimentRun",
    "IndexVariant",
    "compute_factor_effects",
    "dataset_info",
    "findings",
    "render_experiment_markdown",
    "select_best",
]
