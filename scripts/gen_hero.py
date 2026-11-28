#!/usr/bin/env python
"""Generate the deterministic light/dark hero SVGs (T23, D40).

The hero is a 1280x360 banner with the ceibo leaf mark, the six pipeline stages
and the three headline metrics of the committed evaluation reports. It is
written as plain SVG with inline colours and no external references so GitHub
can render it in both themes through a ``<picture>`` element.

Usage:
    python scripts/gen_hero.py            # write both SVGs
    python scripts/gen_hero.py --check    # fail when the committed files drift
    python scripts/gen_hero.py --out DIR  # write to another directory (tests)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evals" / "results"
DEFAULT_OUT = ROOT / "docs" / "assets" / "hero"

PIPELINE = (
    "Pregunta",
    "Guardas",
    "Recuperar BM25+vector",
    "Calificar",
    "Generar [n]",
    "Verificar",
)

THEMES = {
    "light": {
        "bg": "#F7F8FA",
        "surface": "#FFFFFF",
        "border": "#E3E6EB",
        "text": "#14181F",
        "muted": "#5B6472",
        "subtle": "#64707F",
        "accent": "#0F766E",
        "accent_fg": "#FFFFFF",
        "accent_soft": "#E6F4F2",
        "success": "#15803D",
    },
    "dark": {
        "bg": "#0E1116",
        "surface": "#151A21",
        "border": "#262D38",
        "text": "#E8EBF0",
        "muted": "#97A1B0",
        "subtle": "#8A94A5",
        "accent": "#2DD4BF",
        "accent_fg": "#04201D",
        "accent_soft": "#0F2E2B",
        "success": "#4ADE80",
    },
}

HEADLINE_METRICS = (
    ("ndcg@5", "nDCG@5"),
    ("citation_accuracy", "Citas correctas"),
    ("leak_count", "Fugas"),
)


def _load_report() -> tuple[dict, str]:
    """Prefer the committed real-model report; fall back to the fake one."""
    real = RESULTS / "eval.real.json"
    fake = RESULTS / "eval.fake.json"
    if real.is_file():
        return json.loads(real.read_text(encoding="utf-8")), "modelos reales"
    if fake.is_file():
        return json.loads(fake.read_text(encoding="utf-8")), "CI (modelos fake)"
    raise SystemExit("error: no evaluation report found under evals/results/")


def _format_metric(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.4f}"


def _metric_cards(report: dict) -> list[tuple[str, str, str]]:
    cards: list[tuple[str, str, str]] = []
    for key, label in HEADLINE_METRICS:
        metric = report["metrics"][key]
        cards.append((label, _format_metric(float(metric["mean"])), f"n = {metric['n']}"))
    return cards


def _leaf(cx: int, cy: int, colour: str) -> str:
    """Simple ceibo leaf mark built from two mirrored cubic curves."""
    return (
        f'<g transform="translate({cx} {cy})">'
        f'<path d="M0 0 C-26 -6 -46 -28 -46 -52 C-24 -50 -4 -36 0 -12 Z" fill="{colour}"/>'
        f'<path d="M0 0 C26 -6 46 -28 46 -52 C24 -50 4 -36 0 -12 Z" '
        f'fill="{colour}" opacity="0.75"/>'
        f'<path d="M0 -2 L0 24" stroke="{colour}" stroke-width="4" stroke-linecap="round"/>'
        "</g>"
    )


def render_theme(theme: str) -> str:
    """Render one standalone hero SVG for the requested theme."""
    palette = THEMES[theme]
    report, source = _load_report()
    cards = _metric_cards(report)
    width, height = 1280, 360
    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" '
            'aria-labelledby="hero-title hero-desc">'
        ),
        '<title id="hero-title">Ceibo Dental — asistente RAG evaluado</title>',
        (
            '<desc id="hero-desc">Clínica ficticia con datos sintéticos: pregunta, guardas, '
            "recuperación híbrida, calificación, generación citada y verificación.</desc>"
        ),
        f'<rect width="{width}" height="{height}" fill="{palette["bg"]}"/>',
        f'<rect x="24" y="24" width="{width - 48}" height="{height - 48}" rx="16" '
        f'fill="{palette["surface"]}" stroke="{palette["border"]}" stroke-width="1"/>',
    ]
    parts.append(_leaf(84, 104, palette["accent"]))
    parts.append(
        f'<text x="146" y="84" font-family="Inter, Segoe UI, sans-serif" font-size="28" '
        f'font-weight="600" fill="{palette["text"]}">Ceibo Dental</text>'
    )
    parts.append(
        f'<text x="146" y="112" font-family="Inter, Segoe UI, sans-serif" font-size="15" '
        f'fill="{palette["muted"]}">RAG evaluado · asistente de conocimiento '
        "con control de acceso</text>"
    )
    parts.append(
        f'<text x="146" y="136" font-family="Inter, Segoe UI, sans-serif" font-size="13" '
        f'fill="{palette["subtle"]}">{escape(source)} · datos sintéticos</text>'
    )

    card_width, card_height, gap = 168, 96, 16
    start_x = width - 24 - 24 - (card_width * 3) - (gap * 2)
    for index, (label, value, sample) in enumerate(cards):
        x = start_x + index * (card_width + gap)
        parts.append(
            f'<rect x="{x}" y="52" width="{card_width}" height="{card_height}" rx="10" '
            f'fill="{palette["accent_soft"]}" stroke="{palette["border"]}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{x + 16}" y="80" font-family="Inter, Segoe UI, sans-serif" '
            f'font-size="12" font-weight="500" letter-spacing="0.4" '
            f'fill="{palette["muted"]}">{escape(label.upper())}</text>'
        )
        parts.append(
            f'<text x="{x + 16}" y="112" font-family="JetBrains Mono, ui-monospace, monospace" '
            f'font-size="26" font-weight="600" fill="{palette["text"]}">{escape(value)}</text>'
        )
        parts.append(
            f'<text x="{x + 16}" y="134" font-family="Inter, Segoe UI, sans-serif" '
            f'font-size="11" fill="{palette["subtle"]}">{escape(sample)}</text>'
        )

    box_width, box_height, box_gap = 170, 68, 24
    total = len(PIPELINE) * box_width + (len(PIPELINE) - 1) * box_gap
    left = (width - total) // 2
    top = 206
    for index, label in enumerate(PIPELINE):
        x = left + index * (box_width + box_gap)
        fill = palette["accent"] if index == 0 else palette["surface"]
        text = palette["accent_fg"] if index == 0 else palette["text"]
        stroke = palette["accent"] if index == 0 else palette["border"]
        parts.append(
            f'<rect x="{x}" y="{top}" width="{box_width}" height="{box_height}" rx="10" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{x + box_width / 2}" y="{top + 41}" text-anchor="middle" '
            f'font-family="Inter, Segoe UI, sans-serif" font-size="13" font-weight="600" '
            f'fill="{text}">{escape(label)}</text>'
        )
        if index < len(PIPELINE) - 1:
            ax = x + box_width + 5
            ay = top + box_height / 2
            parts.append(
                f'<path d="M{ax} {ay - 5} L{ax + 12} {ay} L{ax} {ay + 5}" '
                f'fill="none" stroke="{palette["muted"]}" stroke-width="2" '
                'stroke-linecap="round" stroke-linejoin="round"/>'
            )

    dataset_n = report["dataset"]["n"]
    parts.append(
        f'<text x="56" y="316" font-family="Inter, Segoe UI, sans-serif" font-size="12" '
        f'fill="{palette["subtle"]}">Preguntas de oro {dataset_n} · métricas de '
        f"{escape(source)} · recuperación híbrida local · auditoría encadenada</text>"
    )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def generate(out: Path) -> list[Path]:
    """Write both theme SVGs into ``out`` and return their paths."""
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for theme in THEMES:
        path = out / f"hero-{theme}.svg"
        # Write bytes so the committed LF endings do not become CRLF on Windows.
        path.write_bytes(render_theme(theme).encode("utf-8"))
        written.append(path)
    return written


def check(out: Path) -> int:
    """Return 0 when the committed SVGs match the generator; print drift otherwise."""
    drift: list[str] = []
    for theme in THEMES:
        path = out / f"hero-{theme}.svg"
        expected = render_theme(theme)
        if not path.is_file():
            drift.append(f"missing {path}")
        elif path.read_text(encoding="utf-8") != expected:
            drift.append(f"drift in {path}")
    if drift:
        for item in drift:
            print(f"error: {item}", file=sys.stderr)
        print("run: python scripts/gen_hero.py", file=sys.stderr)
        return 1
    print("ok: hero SVGs match the generator")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory")
    parser.add_argument("--check", action="store_true", help="verify committed files")
    args = parser.parse_args(argv)
    if args.check:
        return check(args.out)
    for path in generate(args.out):
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
