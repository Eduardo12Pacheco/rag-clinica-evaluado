#!/usr/bin/env python
"""Render the README evaluation tables from the committed JSON reports (T23, D40/D41).

The generated block lives between ``<!-- metrics:start -->`` and
``<!-- metrics:end -->`` in ``README.md`` (Spanish) and ``README.en.md``
(English). Every number comes from ``evals/results/eval.fake.json`` and, when
present, ``evals/results/eval.real.json``; nothing is typed by hand.

Usage:
    python scripts/render_readme_metrics.py --write
    python scripts/render_readme_metrics.py --check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
README_EN = ROOT / "README.en.md"
FAKE_REPORT = ROOT / "evals" / "results" / "eval.fake.json"
REAL_REPORT = ROOT / "evals" / "results" / "eval.real.json"

START = "<!-- metrics:start -->"
END = "<!-- metrics:end -->"

METRICS: tuple[tuple[str, str, str], ...] = (
    ("ndcg@5", "nDCG@5", "nDCG@5"),
    ("faithfulness", "Fidelidad (groundedness)", "Faithfulness (groundedness)"),
    ("citation_accuracy", "Exactitud de citas", "Citation accuracy"),
    ("answer_pass_rate", "Tasa de aprobación", "Answer pass rate"),
    ("leak_count", "Fugas", "Leaks"),
    ("policy_violations", "Violaciones de política", "Policy violations"),
)


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _number(value: float, *, integer: bool = False) -> str:
    if integer:
        return str(int(value))
    return f"{value:.4f}"


def _date(report: dict[str, Any]) -> str:
    return str(report.get("ts", "")).split("T", 1)[0] or "sin fecha"


def _hardware(report: dict[str, Any]) -> str:
    environment = report.get("environment", {})
    parts = [
        str(environment.get("platform") or "plataforma desconocida"),
        str(environment.get("cpu") or "CPU desconocida"),
    ]
    if environment.get("gpu"):
        parts.append(str(environment["gpu"]))
    return " · ".join(parts)


def _metric_rows(report: dict[str, Any], lang: str) -> list[str]:
    rows: list[str] = []
    for key, spanish, english in METRICS:
        metric = report["metrics"].get(key)
        if metric is None:
            continue
        integer = key in {"leak_count", "policy_violations"}
        label = spanish if lang == "es" else english
        value = _number(float(metric["mean"]), integer=integer)
        rows.append(f"| {label} | {value} | {metric['n']} |")
    latency = report.get("latency_ms", {}).get("p95")
    if latency is not None:
        label = "Latencia p95 (ms)" if lang == "es" else "p95 latency (ms)"
        rows.append(f"| {label} | {float(latency):.1f} | {report['dataset']['n']} |")
    return rows


def _fake_block(lang: str) -> list[str]:
    report = _load(FAKE_REPORT)
    if lang == "es":
        caption = (
            "**CI (modelos fake) — regresión de pipeline, no evidencia de calidad.** "
            f"Corrida del {_date(report)}; hardware: {_hardware(report)}; "
            f"n = {report['dataset']['n']}."
        )
        header = "| Métrica | Valor | n |"
    else:
        caption = (
            "**CI (fake models) — pipeline regression, not quality evidence.** "
            f"Run of {_date(report)}; hardware: {_hardware(report)}; "
            f"n = {report['dataset']['n']}."
        )
        header = "| Metric | Value | n |"
    return [caption, "", header, "|---|---:|---:|", *_metric_rows(report, lang)]


def _real_block(lang: str) -> list[str]:
    if not REAL_REPORT.is_file():
        pending = (
            "**Modelos reales:** pendiente (medición con Ollama no ejecutada)."
            if lang == "es"
            else "**Real models:** pending (Ollama measurement not executed)."
        )
        return [pending]
    report = _load(REAL_REPORT)
    environment = report.get("environment", {})
    digests = environment.get("model_digests", {})
    models = report.get("models", {})
    digest_text = (
        ", ".join(f"`{name}@{value[:12]}…`" for name, value in sorted(digests.items()))
        or "sin digests"
    )
    if lang == "es":
        caption = (
            f"**Modelos reales — {_date(report)}.** {_hardware(report)}; "
            f"Ollama {environment.get('ollama_version', 'n/d')}; "
            f"chat `{models.get('chat', 'n/d')}`, embeddings `{models.get('embeddings', 'n/d')}`; "
            f"digests: {digest_text}; n = {report['dataset']['n']}."
        )
        header = "| Métrica | Valor | n |"
    else:
        caption = (
            f"**Real models — {_date(report)}.** {_hardware(report)}; "
            f"Ollama {environment.get('ollama_version', 'n/a')}; "
            f"chat `{models.get('chat', 'n/a')}`, embeddings `{models.get('embeddings', 'n/a')}`; "
            f"digests: {digest_text}; n = {report['dataset']['n']}."
        )
        header = "| Metric | Value | n |"
    return [caption, "", header, "|---|---:|---:|", *_metric_rows(report, lang)]


def render_block(lang: str) -> str:
    """Return the full metrics block, markers included, for one language."""
    lines = [START, *_fake_block(lang), "", *_real_block(lang), END]
    return "\n".join(lines)


def replace_block(text: str, block: str) -> str:
    """Replace the marker-delimited block, adding it when the markers are absent."""
    start = text.find(START)
    end = text.find(END)
    if start == -1 or end == -1 or end < start:
        raise ValueError(f"metrics markers not found (expected {START} … {END})")
    return text[:start] + block + text[end + len(END) :]


def _write(path: Path, block: str) -> bool:
    original = path.read_text(encoding="utf-8")
    updated = replace_block(original, block)
    if updated == original:
        return False
    path.write_text(updated, encoding="utf-8")
    return True


def main(argv: list[str] | None = None) -> int:
    """Write or verify both README metrics blocks."""
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true", help="update README files")
    group.add_argument("--check", action="store_true", help="verify README files")
    args = parser.parse_args(argv)
    if not FAKE_REPORT.is_file():
        print(f"error: missing evaluation report: {FAKE_REPORT}", file=sys.stderr)
        return 1

    drift: list[str] = []
    for path, lang in ((README, "es"), (README_EN, "en")):
        block = render_block(lang)
        if args.check:
            current = path.read_text(encoding="utf-8")
            expected = replace_block(current, block)
            if expected != current:
                drift.append(f"drift in {path.name}")
        else:
            changed = _write(path, block)
            print(f"{'updated' if changed else 'unchanged'} {path.name}")
    if drift:
        for item in drift:
            print(f"error: {item}", file=sys.stderr)
        print("run: python scripts/render_readme_metrics.py --write", file=sys.stderr)
        return 1
    if args.check:
        print("ok: README metrics match the committed reports")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
