"""Documentation contract: structure, links, ADRs and generated metrics (T23, S66/D40)."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
README_EN = ROOT / "README.en.md"
DOCS = ROOT / "docs"
ADR_DIR = DOCS / "adr"
DISCLAIMER = "Clínica ficticia con datos sintéticos — demostración de portafolio."
LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def _headings(path: Path) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    in_fence = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING.match(line)
        if match:
            found.append((len(match.group(1)), match.group(2)))
    return found


def _markdown_files() -> list[Path]:
    files = [README, README_EN, *sorted(DOCS.glob("*.md"))]
    files.extend(sorted(ADR_DIR.glob("*.md")))
    return files


def test_readme_is_within_the_line_budget() -> None:
    lines = README.read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 170, f"README.md has {len(lines)} lines (max 170)"


def test_english_mirror_has_the_same_heading_structure() -> None:
    spanish = _headings(README)
    english = _headings(README_EN)
    assert [level for level, _ in spanish] == [level for level, _ in english]
    assert len(spanish) == len(english)
    assert len(spanish) >= 8


def test_every_relative_link_resolves() -> None:
    missing: list[str] = []
    for path in _markdown_files():
        text = path.read_text(encoding="utf-8")
        for target in LINK.findall(text):
            candidate = target.strip()
            if candidate.startswith("<") and candidate.endswith(">"):
                candidate = candidate[1:-1]
            if not candidate or candidate.startswith(("http://", "https://", "mailto:", "#")):
                continue
            clean = candidate.split("#", 1)[0].split("?", 1)[0]
            if not clean:
                continue
            resolved = (path.parent / clean).resolve()
            if not resolved.exists():
                missing.append(f"{path.relative_to(ROOT)} -> {target}")
    assert missing == [], "broken relative links:\n" + "\n".join(missing)


def test_every_adr_has_the_four_required_sections() -> None:
    adrs = [
        path
        for path in sorted(ADR_DIR.glob("[0-9][0-9][0-9][0-9]-*.md"))
        if not path.name.startswith("0000")
    ]
    assert len(adrs) >= 9, f"expected at least 9 ADRs, found {len(adrs)}"
    required = ("## Context", "## Decision", "## Consequences", "## Alternatives considered")
    for path in adrs:
        text = path.read_text(encoding="utf-8")
        headings = [line.strip() for line in text.splitlines()]
        missing = [section for section in required if section not in headings]
        assert missing == [], f"{path.name} is missing sections {missing}"


def test_readme_covers_the_required_structure() -> None:
    text = README.read_text(encoding="utf-8")
    assert "<!-- metrics:start -->" in text
    assert "<!-- metrics:end -->" in text
    assert "<picture>" in text
    assert "hero-light.svg" in text
    assert "hero-dark.svg" in text
    for badge in (
        "actions/workflows/ci.yml/badge.svg",
        "img.shields.io/badge/license-MIT",
        "img.shields.io/badge/python-3.12",
        "img.shields.io/github/v/release/",
    ):
        assert badge in text, f"missing badge {badge}"
    assert "docs/assets/demo.gif" in text
    for screen in ("playground", "documentos", "experimentos", "evaluacion"):
        assert f"docs/assets/screenshots/{screen}-light.png" in text
        assert f"docs/assets/screenshots/{screen}-dark.png" in text
    for command in (
        "install.sh",
        "install.ps1",
        "uv tool install",
        "docker compose",
        "claude mcp add",
    ):
        assert command in text, f"missing quickstart command {command}"
    assert "README.en.md" in text
    assert "## Limitaciones" in text
    assert "MIT" in text
    assert DISCLAIMER in text
    assert "86 fragmentos" in text


def test_metrics_block_matches_the_committed_reports() -> None:
    for readme in (README, README_EN):
        assert "<!-- metrics:start -->" in readme.read_text(encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "scripts/render_readme_metrics.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_docs_do_not_leak_absolute_home_paths_or_secrets() -> None:
    for path in _markdown_files():
        text = path.read_text(encoding="utf-8")
        assert "/home/" not in text, f"{path.relative_to(ROOT)} contains an absolute home path"
        assert not re.search(r"sk-[A-Za-z0-9_-]{16,}", text), f"{path.name} contains a secret"


def _lines_before(text: str, heading: str, count: int = 18) -> str:
    index = text.index(heading)
    return "\n".join(text[:index].splitlines()[-count:])


def test_readme_shows_the_citation_source_capture() -> None:
    for path in (README, README_EN):
        text = path.read_text(encoding="utf-8")
        assert "docs/assets/screenshots/playground-cita-light.png" in text
        assert "docs/assets/screenshots/playground-cita-dark.png" in text


def test_readme_declares_the_published_release_above_the_quickstart() -> None:
    cases = (
        (README, "## Inicio rápido", "publicada"),
        (README_EN, "## Quickstart", "published"),
    )
    for path, heading, status in cases:
        text = path.read_text(encoding="utf-8")
        block = _lines_before(text, heading)
        assert "v0.1.0" in block, f"{path.name}: the release note is missing"
        assert status in block.lower(), f"{path.name}: the note must say the release is {status}"
        assert "uv sync --all-extras --group dev" in block, (
            f"{path.name}: the from-source command must be given above the quickstart"
        )


def test_limitations_state_the_ci_built_bundles() -> None:
    spanish = README.read_text(encoding="utf-8").split("## Limitaciones", 1)[1]
    spanish = spanish.split("\n## ", 1)[0]
    assert "no se construyeron" not in spanish
    assert "pendiente" not in spanish.lower()
    assert "macOS arm64 y Windows x64 se construyen y prueban en CI" in spanish
    english = README_EN.read_text(encoding="utf-8").split("## Limitations", 1)[1]
    english = english.split("\n## ", 1)[0]
    assert "never built" not in english
    assert "pending" not in english.lower()
    assert "macOS arm64 and Windows x64 bundles are built and tested in CI" in english
