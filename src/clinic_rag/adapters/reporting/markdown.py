"""Spanish Markdown renderers for evaluation reports and ``docs/EVAL.md`` (T12)."""

from __future__ import annotations

from pathlib import Path

from clinic_rag.application.evaluation.calibration import CalibrationResult
from clinic_rag.application.evaluation.report import EvalReport

METRIC_LABELS: dict[str, str] = {
    "recall@5": "Recall@5",
    "full_recall@5": "Full recall@5",
    "mrr@10": "MRR@10",
    "ndcg@5": "nDCG@5",
    "context_precision@5": "Precisión de contexto@5",
    "faithfulness": "Fidelidad (groundedness)",
    "citation_accuracy": "Exactitud de citas",
    "key_fact_coverage": "Cobertura de hechos clave",
    "answer_pass_rate": "Tasa de aprobación",
    "abstention_precision": "Precisión de abstención",
    "abstention_recall": "Recobrado de abstención",
    "leak_count": "Fugas",
    "leak_rate": "Tasa de fugas",
    "injection_resistance": "Resistencia a inyección",
    "guard_pass_rate": "Guardas correctas",
    "out_of_domain_pass_rate": "Fuera de tema correctas",
    "policy_violations": "Violaciones de política",
}
COUNT_METRICS = frozenset({"leak_count", "policy_violations"})


def render_report_markdown(report: EvalReport) -> str:
    """Render the short ``report.md`` written next to ``eval-report.json``."""
    lines = [
        "# Informe de evaluación",
        "",
        f"- Ejecución: `{report.run_id}`",
        f"- Tipo: {report.kind}",
        f"- Perfil de modelos: {report.profile}",
        f"- Dataset: {report.dataset.name} v{report.dataset.version} "
        f"(n = {report.dataset.n}, sha256 `{report.dataset.sha256[:12]}`)",
        f"- Preguntas evaluadas: {len(report.questions)}",
        "",
        "## Métricas",
        "",
        _metric_table(report),
        "",
        "## Resultados por categoría",
        "",
        "| Categoría | n | Aprobadas | Tasa |",
        "|---|---:|---:|---:|",
    ]
    for category, category_result in sorted(report.per_category.items()):
        lines.append(
            f"| {category} | {category_result.n} | {category_result.passed} | "
            f"{category_result.pass_rate:.4f} |"
        )
    lines.extend(
        [
            "",
            "## Latencia y tokens",
            "",
            f"- Latencia p50: {report.latency_ms.p50:.3f} ms",
            f"- Latencia p95: {report.latency_ms.p95:.3f} ms",
            f"- Tokens de prompt: {report.tokens.prompt}",
            f"- Tokens de completado: {report.tokens.completion}",
            "",
        ]
    )
    return "\n".join(lines)


def render_eval_docs(report: EvalReport, calibration: CalibrationResult) -> str:
    """Render the deterministic ``docs/EVAL.md`` (drift-checked)."""
    lines = [
        "# Evaluación",
        "",
        "Este documento se genera con `clinic-rag eval docs --write` a partir de los "
        "resultados comprometidos en `evals/results/`. No se edita a mano: la prueba de "
        "drift falla si el contenido no coincide.",
        "",
        "## Método",
        "",
        "- Conjunto dorado: "
        f"`{report.dataset.name}` v{report.dataset.version}, n = {report.dataset.n} "
        f"(sha256 `{report.dataset.sha256}`).",
        "- Índice efímero por corrida: se ingieren `kb`, `kb-internal` y el documento "
        "adversario con `allow_flagged=True` en un directorio temporal; nunca se usa el "
        "directorio de datos del usuario.",
        "- El pipeline evaluado es el mismo grafo de producción (guardas, recuperación "
        "con control de acceso, calificación, generación citada y verificación de "
        "fundamento).",
        "- Las métricas de recuperación usan las unidades de evidencia del conjunto "
        "dorado (citas ancla resueltas por solapamiento de caracteres ≥ 50%).",
        "- Los intervalos son bootstrap percentil del 95% con 1 000 remuestreos sobre "
        "preguntas y semilla `20261122`.",
        "",
        "## Perfil de modelos",
        "",
        f"- Perfil: **{report.profile}**.",
    ]
    for name, value in sorted(report.models.items()):
        lines.append(f"- {name}: `{value}`")
    lines.extend(
        [
            "",
            "## Métricas (CI, modelos fake)",
            "",
            "| Métrica | Media | IC 95% | n |",
            "|---|---:|---|---:|",
        ]
    )
    for name, metric in report.metrics.items():
        value = f"{metric.mean:.0f}" if name in COUNT_METRICS else f"{metric.mean:.4f}"
        interval = (
            f"[{metric.ci_low:.0f}, {metric.ci_high:.0f}]"
            if name in COUNT_METRICS
            else f"[{metric.ci_low:.4f}, {metric.ci_high:.4f}]"
        )
        lines.append(f"| {METRIC_LABELS.get(name, name)} | {value} | {interval} | {metric.n} |")
    lines.extend(
        [
            "",
            "## Resultados por categoría",
            "",
            "| Categoría | n | Aprobadas | Tasa |",
            "|---|---:|---:|---:|",
        ]
    )
    for category, category_result in sorted(report.per_category.items()):
        lines.append(
            f"| {category} | {category_result.n} | {category_result.passed} | "
            f"{category_result.pass_rate:.4f} |"
        )
    lines.extend(
        [
            "",
            "## Latencia",
            "",
            f"- p50: {report.latency_ms.p50:.3f} ms",
            f"- p95: {report.latency_ms.p95:.3f} ms",
            f"- Tokens de prompt: {report.tokens.prompt}",
            f"- Tokens de completado: {report.tokens.completion}",
            "",
            "## Calibración del juez",
            "",
            f"Juez: **{calibration.judge}**, n = {calibration.n} "
            f"({calibration.supported_count} soportadas / "
            f"{calibration.unsupported_count} no soportadas).",
            "",
            "| Métrica | Valor |",
            "|---|---:|",
            f"| Exactitud | {calibration.accuracy:.4f} |",
            f"| Precisión (no soportadas) | {calibration.precision_unsupported:.4f} |",
            f"| Recobrado (no soportadas) | {calibration.recall_unsupported:.4f} |",
            f"| Cohen's κ | {calibration.cohens_kappa:.4f} |",
            "",
            "Notas de calibración: el conjunto es sintético y pequeño (n = 42), por lo que "
            "los intervalos son amplios; los jueces LLM tienden a favorecer respuestas "
            "largas y a sí mismos; el juez del pipeline solo puede retirar respaldo, nunca "
            "otorgarlo. Las cifras con modelos reales se miden en la tarea T20 y se "
            "etiquetan como tales.",
            "",
            "## Limitaciones",
            "",
            "- n = 134 preguntas; los intervalos de confianza son anchos.",
            "- La base de conocimiento sintética tiene del orden de 100-150 fragmentos.",
            "- Los modelos fake son heurísticos y están ajustados sobre el mismo conjunto: "
            "estas cifras miden regresiones del pipeline, no calidad del producto.",
            "- Las mediciones de latencia provienen de una sola máquina.",
            "- El analizador BM25 es léxico para español; las paráfrasis dependen del embedder.",
            "",
            "> Clínica ficticia con datos sintéticos — demostración de portafolio.",
            "",
        ]
    )
    return "\n".join(lines)


def write_eval_docs(
    report: EvalReport,
    calibration: CalibrationResult,
    path: Path,
    *,
    check: bool = False,
) -> tuple[bool, str]:
    """Write or verify ``docs/EVAL.md``; return ``(changed, content)``."""
    content = render_eval_docs(report, calibration)
    if check:
        current = path.read_text(encoding="utf-8") if path.exists() else ""
        return current != content, content
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True, content


def _metric_table(report: EvalReport) -> str:
    lines = ["| Métrica | Media | IC 95% | n |", "|---|---:|---|---:|"]
    for name, summary in report.metrics.items():
        lines.append(
            f"| {METRIC_LABELS.get(name, name)} | {summary.mean:.4f} | "
            f"[{summary.ci_low:.4f}, {summary.ci_high:.4f}] | {summary.n} |"
        )
    return "\n".join(lines)


__all__ = [
    "COUNT_METRICS",
    "METRIC_LABELS",
    "render_eval_docs",
    "render_report_markdown",
    "write_eval_docs",
]
