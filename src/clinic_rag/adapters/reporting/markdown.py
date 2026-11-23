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


def render_eval_docs(  # noqa: PLR0913 - explicit report inputs
    report: EvalReport,
    calibration: CalibrationResult,
    *,
    real: EvalReport | None = None,
    real_calibration: CalibrationResult | None = None,
    real_ablation: EvalReport | None = None,
    real_quick: EvalReport | None = None,
) -> str:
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
            "otorgarlo. Las cifras con modelos reales se miden con Ollama y se "
            "etiquetan como tales.",
            "",
            "## Limitaciones",
            "",
            "- n = 134 preguntas; los intervalos de confianza son anchos.",
            "- La base de conocimiento sintética tiene 86 fragmentos "
            "(16 documentos: 15 públicos y 1 interno).",
            "- Los modelos fake son heurísticos y están ajustados sobre el mismo conjunto: "
            "estas cifras miden regresiones del pipeline, no calidad del producto.",
            "- Las mediciones de latencia provienen de una sola máquina.",
            "- El analizador BM25 es léxico para español; las paráfrasis dependen del embedder.",
            "",
            "> Clínica ficticia con datos sintéticos — demostración de portafolio.",
            "",
        ]
    )
    if real is not None:
        lines.extend(
            _eval_real_section(
                real,
                real_calibration or calibration,
                ablation=real_ablation,
                quick_baseline=real_quick,
            )
        )
    return "\n".join(lines)


def _eval_real_section(
    report: EvalReport,
    calibration: CalibrationResult,
    *,
    ablation: EvalReport | None = None,
    quick_baseline: EvalReport | None = None,
) -> list[str]:
    """Render the append-only real-model section of ``docs/EVAL.md``."""
    lines = [
        "## Resultados con modelos reales",
        "",
        "Medición con Ollama (`bge-m3` + `qwen2.5:7b-instruct`) y, cuando se indica, "
        "el reranker ONNX. Las cifras se producen con comandos comprometidos en "
        "`evals/results/`; no se editan a mano.",
        "",
        "### Entorno",
        "",
    ]
    environment = report.environment
    if environment is not None:
        lines.extend(
            [
                f"- Sistema: {environment.os} ({environment.platform}).",
                f"- CPU: {environment.cpu}.",
                f"- GPU: {environment.gpu or 'no detectada'}.",
                f"- Python: {environment.python}; Ollama: {environment.ollama_version or 'n/d'}.",
                f"- Embeddings: `{environment.embeddings or 'n/d'}`; "
                f"reranker: `{environment.reranker or 'n/d'}`; "
                f"juez: `{environment.judge or 'n/d'}`.",
                f"- Fecha: {environment.created_at}.",
            ]
        )
        if environment.model_digests:
            lines.append("- Digests de modelos:")
            for name, digest in sorted(environment.model_digests.items()):
                lines.append(f"  - `{name}`: `{digest}`")
    else:
        lines.append("- Entorno no registrado en este informe.")
    lines.extend(
        [
            "",
            f"### Métricas — {calibration_label(report)}",
            "",
            "| Métrica | Media | IC 95% | n |",
            "|---|---:|---|---:|",
        ]
    )
    lines.extend(_metric_rows(report))
    lines.extend(
        [
            "",
            "### Resultados por categoría",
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
    splits = report.split_metrics()
    if splits["dev"] or splits["test"]:
        lines.extend(
            [
                "",
                "### Selección sobre dev y confirmación en test",
                "",
                "Los valores por defecto se eligen con las preguntas impares de "
                "`single_hop`, `multi_hop` y `paraphrase` (dev) y se confirman con el "
                "resto (test); se reportan ambas mitades.",
                "",
                "| Métrica | dev | test |",
                "|---|---:|---:|",
            ]
        )
        for name in ("answer_pass_rate", "key_fact_coverage", "faithfulness", "citation_accuracy"):
            dev = splits["dev"].get(name)
            test = splits["test"].get(name)
            if dev is None and test is None:
                continue
            left = f"{dev.mean:.4f} (n={dev.n})" if dev is not None else "—"
            right = f"{test.mean:.4f} (n={test.n})" if test is not None else "—"
            lines.append(f"| {METRIC_LABELS.get(name, name)} | {left} | {right} |")
    lines.extend(
        [
            "",
            "### Latencia y tokens",
            "",
            f"- p50: {report.latency_ms.p50:.3f} ms",
            f"- p95: {report.latency_ms.p95:.3f} ms",
            f"- Tokens de prompt: {report.tokens.prompt}",
            f"- Tokens de completado: {report.tokens.completion}",
            "",
            "### Calibración del juez LLM",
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
        ]
    )
    if ablation is not None:
        lines.extend(_ablation_table(quick_baseline or report, ablation, quick=quick_baseline))
    lines.extend(
        [
            "",
            "### Limitaciones de la medición real",
            "",
            "- La base de conocimiento y el conjunto dorado fueron escritos por el mismo "
            "agente: el solapamiento léxico es optimista.",
            "- Los valores por defecto se eligen en la mitad `dev` y se confirman en la "
            "mitad `test`; ambas se reportan.",
            "- n = 134 preguntas sintéticas y una sola máquina: los intervalos son amplios.",
            "- `qwen2.5:7b-instruct` puede devolver JSON inválido; el pipeline reintenta una "
            "reparación y cuenta el fallo como protocolo.",
            "",
            "> Clínica ficticia con datos sintéticos — demostración de portafolio.",
            "",
        ]
    )
    return lines


def calibration_label(report: EvalReport) -> str:
    """Return the Spanish model-profile label of an evaluation report."""
    return "modelos reales" if report.profile == "real" else "CI (modelos fake)"


def _metric_rows(report: EvalReport) -> list[str]:
    lines: list[str] = []
    for name, metric in report.metrics.items():
        value = f"{metric.mean:.0f}" if name in COUNT_METRICS else f"{metric.mean:.4f}"
        interval = (
            f"[{metric.ci_low:.0f}, {metric.ci_high:.0f}]"
            if name in COUNT_METRICS
            else f"[{metric.ci_low:.4f}, {metric.ci_high:.4f}]"
        )
        lines.append(f"| {METRIC_LABELS.get(name, name)} | {value} | {interval} | {metric.n} |")
    return lines


def _ablation_table(
    baseline: EvalReport,
    ablation: EvalReport,
    *,
    quick: EvalReport | None = None,
) -> list[str]:
    scope = "Rápida (n = 40)" if quick is not None else "Corrida completa"
    lines = [
        "",
        "### Ablación del pipeline",
        "",
        f"{scope}: configuración completa frente a la ablación sin re-recuperación, "
        "sin regeneración y sin juez (`CLINIC_MAX_RETRIEVAL_ROUNDS=0`, "
        "`CLINIC_MAX_GENERATION_ATTEMPTS=1`, `CLINIC_JUDGE=off`).",
        "",
        "| Métrica | Completa | Ablación | Δ |",
        "|---|---:|---:|---:|",
    ]
    for name in sorted(set(baseline.metrics) & set(ablation.metrics)):
        left = baseline.metrics[name]
        right = ablation.metrics[name]
        lines.append(
            f"| {METRIC_LABELS.get(name, name)} | {left.mean:.4f} "
            f"[{left.ci_low:.4f}, {left.ci_high:.4f}] | {right.mean:.4f} "
            f"[{right.ci_low:.4f}, {right.ci_high:.4f}] | {right.mean - left.mean:+.4f} |"
        )
    return lines


def write_eval_docs(  # noqa: PLR0913 - explicit report inputs
    report: EvalReport,
    calibration: CalibrationResult,
    path: Path,
    *,
    check: bool = False,
    real: EvalReport | None = None,
    real_calibration: CalibrationResult | None = None,
    real_ablation: EvalReport | None = None,
    real_quick: EvalReport | None = None,
) -> tuple[bool, str]:
    """Write or verify ``docs/EVAL.md``; return ``(changed, content)``."""
    content = render_eval_docs(
        report,
        calibration,
        real=real,
        real_calibration=real_calibration,
        real_ablation=real_ablation,
        real_quick=real_quick,
    )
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
    "calibration_label",
    "render_eval_docs",
    "render_report_markdown",
    "write_eval_docs",
]
