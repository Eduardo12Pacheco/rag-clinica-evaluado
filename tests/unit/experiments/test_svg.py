"""SVG chart generation: XML validity, determinism and dark tokens (S40)."""

from __future__ import annotations

import pytest
from defusedxml import ElementTree as ET

from clinic_rag.adapters.reporting.svg import factor_bars_svg, grouped_bar_svg

NS = "{http://www.w3.org/2000/svg}"


def _parse(svg: str) -> ET.Element:
    return ET.fromstring(svg)


def test_grouped_bar_chart_is_valid_deterministic_and_accessible() -> None:
    first = grouped_bar_svg(
        title="nDCG por chunking",
        description="Comparación de modos",
        labels=["fixed_400_80", "markdown_600"],
        series={"bm25": [0.61, 0.64], "hybrid": [0.68, 0.72]},
    )
    assert first == grouped_bar_svg(
        title="nDCG por chunking",
        description="Comparación de modos",
        labels=["fixed_400_80", "markdown_600"],
        series={"bm25": [0.61, 0.64], "hybrid": [0.68, 0.72]},
    )
    root = _parse(first)
    assert root.tag == f"{NS}svg"
    title = root.find(f"{NS}title")
    desc = root.find(f"{NS}desc")
    assert title is not None
    assert title.text == "nDCG por chunking"
    assert desc is not None
    assert desc.text == "Comparación de modos"
    assert root.attrib["role"] == "img"
    assert "prefers-color-scheme: dark" in first
    assert "var(--chart-1)" in first
    assert "0.720" in first
    assert "http://" not in first.replace('xmlns="http://www.w3.org/2000/svg"', "")


def test_factor_bars_are_ordered_by_value() -> None:
    svg = factor_bars_svg(
        title="Efecto de recuperación",
        description="Media marginal",
        values={"bm25": 0.52, "vector": 0.61, "hybrid": 0.68},
    )
    root = _parse(svg)
    labels = [
        node.text
        for node in root.findall(f".//{NS}text")
        if node.text in {"bm25", "vector", "hybrid"}
    ]
    assert labels == ["hybrid", "vector", "bm25"]
    assert "0.680" in svg


def test_empty_charts_are_rejected() -> None:
    with pytest.raises(ValueError, match="at least one label"):
        grouped_bar_svg(title="t", description="d", labels=[], series={})
    with pytest.raises(ValueError, match="at least one level"):
        factor_bars_svg(title="t", description="d", values={})
