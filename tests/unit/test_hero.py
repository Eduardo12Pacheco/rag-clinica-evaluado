"""Hero SVG generator contract (T23, D40)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "gen_hero.py"
HERO = ROOT / "docs" / "assets" / "hero"
SVG_NS = "{http://www.w3.org/2000/svg}"
PIPELINE_LABELS = (
    "Pregunta",
    "Guardas",
    "Recuperar BM25+vector",
    "Calificar",
    "Generar [n]",
    "Verificar",
)


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed script path and argv
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_committed_hero_svgs_match_the_generator() -> None:
    result = _run("--check")
    assert result.returncode == 0, result.stderr or result.stdout


def test_hero_svgs_are_valid_and_have_required_structure() -> None:
    for theme in ("light", "dark"):
        path = HERO / f"hero-{theme}.svg"
        assert path.is_file(), f"missing {path}"
        root = ET.fromstring(  # noqa: S314 - trusted committed generated SVG
            path.read_text(encoding="utf-8")
        )
        assert root.tag == f"{SVG_NS}svg"
        assert root.get("width") == "1280"
        assert root.get("height") == "360"
        assert root.get("viewBox") == "0 0 1280 360"
        title = root.find(f"{SVG_NS}title")
        assert title is not None
        assert (title.text or "").strip()
        text = path.read_text(encoding="utf-8")
        for label in PIPELINE_LABELS:
            assert label in text, f"{path.name} is missing pipeline label {label!r}"
        assert 'href="http' not in text
        assert "url(http" not in text
        assert "@import" not in text


def test_generator_is_deterministic_and_reads_committed_metrics(tmp_path: Path) -> None:
    first = _run("--out", str(tmp_path / "a"))
    second = _run("--out", str(tmp_path / "b"))
    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    for theme in ("light", "dark"):
        one = (tmp_path / "a" / f"hero-{theme}.svg").read_bytes()
        two = (tmp_path / "b" / f"hero-{theme}.svg").read_bytes()
        assert one == two
        assert one == (HERO / f"hero-{theme}.svg").read_bytes()

    report = json.loads((ROOT / "evals" / "results" / "eval.real.json").read_text("utf-8"))
    text = (HERO / "hero-light.svg").read_text(encoding="utf-8")
    assert "n = 134" in text
    for metric in ("ndcg@5", "citation_accuracy", "leak_count"):
        value = report["metrics"][metric]["mean"]
        rendered = "0" if value == 0 else f"{value:.4f}"
        assert rendered in text, f"hero does not render {metric}={rendered}"
    assert re.search(r"modelos reales", text)
