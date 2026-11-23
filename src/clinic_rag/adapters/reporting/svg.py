"""Self-contained SVG charts for experiment reports (S40, D28).

Charts are deterministic, carry ``<title>``/``<desc>`` for accessibility and
draw every colour through the DESIGN.md token palette exposed as CSS variables,
with a ``prefers-color-scheme: dark`` override. No external assets or scripts.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from xml.sax.saxutils import escape

WIDTH = 720
CHART_TOP = 56
PLOT_HEIGHT = 236
BOTTOM = 64
LEFT = 56
RIGHT = 24
SERIES_CLASSES = ("chart-1", "chart-2", "chart-3", "chart-4", "chart-5")
MAX_VALUE_LABELS = 3
DARK_OVERRIDE = (
    "@media (prefers-color-scheme: dark){svg{--chart-1:#2DD4BF;--chart-2:#60A5FA;"
    "--chart-3:#FBBF24;--chart-4:#F87171;--chart-5:#97A1B0;--chart-bg:#151A21;"
    "--chart-surface:#1B212A;--chart-text:#E8EBF0;--chart-muted:#97A1B0;"
    "--chart-grid:#262D38;}}"
)
BASE_STYLE = (
    "svg{--chart-1:#0F766E;--chart-2:#1D4ED8;--chart-3:#B45309;--chart-4:#B91C1C;"
    "--chart-5:#5B6472;--chart-bg:#FFFFFF;--chart-surface:#F1F3F6;--chart-text:#14181F;"
    "--chart-muted:#5B6472;--chart-grid:#E3E6EB;font-family:Inter,system-ui,sans-serif;}"
)


def grouped_bar_svg(
    *,
    title: str,
    description: str,
    labels: Sequence[str],
    series: Mapping[str, Sequence[float]],
    y_label: str = "nDCG",
) -> str:
    """Render grouped bars (one group per label, one bar per series)."""
    if not labels:
        raise ValueError("grouped_bar_svg needs at least one label")
    names = list(series)
    values = [float(value) for items in series.values() for value in items]
    top = max([1.0, *values])
    plot_width = WIDTH - LEFT - RIGHT
    group_width = plot_width / len(labels)
    bar_width = min(42.0, group_width * 0.72 / max(1, len(names)))
    parts = [
        _header(title, description, y_label),
        f'<rect class="chart-bg" x="0" y="0" width="{WIDTH}" height="{_height()}" />',
        _axes(top),
    ]
    for index, label in enumerate(labels):
        group_x = LEFT + index * group_width + (group_width - bar_width * len(names)) / 2
        parts.append(
            f'<text class="axis-label" x="{_fmt(group_x + bar_width * len(names) / 2)}" '
            f'y="{CHART_TOP + PLOT_HEIGHT + 24}" text-anchor="middle">{escape(label)}</text>'
        )
        for position, name in enumerate(names):
            value = float(series[name][index])
            bar_height = PLOT_HEIGHT * value / top
            x = group_x + position * bar_width
            y = CHART_TOP + PLOT_HEIGHT - bar_height
            parts.append(
                f'<rect class="bar {SERIES_CLASSES[position % len(SERIES_CLASSES)]}" '
                f'x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(bar_width - 4)}" '
                f'height="{_fmt(bar_height)}" rx="2" />'
            )
            if len(names) <= MAX_VALUE_LABELS:
                parts.append(
                    f'<text class="value-label" x="{_fmt(x + (bar_width - 4) / 2)}" '
                    f'y="{_fmt(y - 6)}" text-anchor="middle">{value:.3f}</text>'
                )
    for position, name in enumerate(names):
        legend_x = LEFT + position * 140
        parts.append(
            f'<rect class="bar {SERIES_CLASSES[position % len(SERIES_CLASSES)]}" '
            f'x="{legend_x}" y="24" width="12" height="12" rx="2" />'
        )
        parts.append(f'<text class="legend" x="{legend_x + 18}" y="34">{escape(name)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def factor_bars_svg(
    *,
    title: str,
    description: str,
    values: Mapping[str, float],
    y_label: str = "nDCG medio",
) -> str:
    """Render one bar per factor level, ordered by descending value."""
    if not values:
        raise ValueError("factor_bars_svg needs at least one level")
    levels = sorted(values, key=lambda level: (-float(values[level]), level))
    top = max([1.0, *(float(value) for value in values.values())])
    plot_width = WIDTH - LEFT - RIGHT
    slot = plot_width / len(levels)
    bar_width = min(88.0, slot * 0.62)
    parts = [
        _header(title, description, y_label),
        f'<rect class="chart-bg" x="0" y="0" width="{WIDTH}" height="{_height()}" />',
        _axes(top),
    ]
    for index, level in enumerate(levels):
        value = float(values[level])
        bar_height = PLOT_HEIGHT * value / top
        x = LEFT + index * slot + (slot - bar_width) / 2
        y = CHART_TOP + PLOT_HEIGHT - bar_height
        parts.append(
            f'<rect class="bar {SERIES_CLASSES[index % len(SERIES_CLASSES)]}" '
            f'x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(bar_width)}" '
            f'height="{_fmt(bar_height)}" rx="2" />'
        )
        parts.append(
            f'<text class="value-label" x="{_fmt(x + bar_width / 2)}" '
            f'y="{_fmt(y - 6)}" text-anchor="middle">{value:.3f}</text>'
        )
        parts.append(
            f'<text class="axis-label" x="{_fmt(x + bar_width / 2)}" '
            f'y="{CHART_TOP + PLOT_HEIGHT + 24}" text-anchor="middle">{escape(level)}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _header(title: str, description: str, y_label: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" '
        f'height="{_height()}" viewBox="0 0 {WIDTH} {_height()}" '
        'role="img" aria-labelledby="chart-title chart-desc">'
        f'<title id="chart-title">{escape(title)}</title>'
        f'<desc id="chart-desc">{escape(description)}</desc>'
        f"<style>{BASE_STYLE}{DARK_OVERRIDE}"
        ".chart-bg{fill:var(--chart-bg);}"
        ".grid{stroke:var(--chart-grid);stroke-width:1;}"
        ".axis{stroke:var(--chart-muted);stroke-width:1;}"
        ".chart-1{fill:var(--chart-1);}.chart-2{fill:var(--chart-2);}"
        ".chart-3{fill:var(--chart-3);}.chart-4{fill:var(--chart-4);}"
        ".chart-5{fill:var(--chart-5);}"
        ".axis-label,.legend,.value-label{fill:var(--chart-muted);font-size:12px;}"
        ".value-label{fill:var(--chart-text);font-size:11px;}"
        ".legend{font-size:12px;}"
        "</style>"
        f'<text class="axis-label" x="{LEFT}" y="{CHART_TOP - 24}">{escape(y_label)}</text>'
    )


def _axes(top: float) -> str:
    parts: list[str] = []
    plot_width = WIDTH - LEFT - RIGHT
    for step in range(5):
        fraction = step / 4
        value = top * fraction
        y = CHART_TOP + PLOT_HEIGHT - PLOT_HEIGHT * fraction
        parts.append(
            f'<line class="grid" x1="{LEFT}" y1="{_fmt(y)}" '
            f'x2="{LEFT + plot_width}" y2="{_fmt(y)}" />'
        )
        parts.append(
            f'<text class="axis-label" x="{LEFT - 8}" y="{_fmt(y + 4)}" '
            f'text-anchor="end">{value:.2f}</text>'
        )
    parts.append(
        f'<line class="axis" x1="{LEFT}" y1="{CHART_TOP + PLOT_HEIGHT}" '
        f'x2="{LEFT + plot_width}" y2="{CHART_TOP + PLOT_HEIGHT}" />'
    )
    return "".join(parts)


def _height() -> int:
    return CHART_TOP + PLOT_HEIGHT + BOTTOM


def _fmt(value: float) -> str:
    return f"{value:.2f}"


__all__ = ["factor_bars_svg", "grouped_bar_svg"]
