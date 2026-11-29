"""Version consistency checks (S3)."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

import clinic_rag

ROOT = Path(__file__).resolve().parents[2]


def _pyproject_version() -> str:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return str(data["project"]["version"])


def test_pyproject_version_matches_package() -> None:
    assert _pyproject_version() == clinic_rag.__version__


def test_changelog_top_entry_matches_package_when_present() -> None:
    changelog = ROOT / "CHANGELOG.md"
    if not changelog.exists():
        return
    match = re.search(
        r"^## \[(\d+\.\d+\.\d+)\]",
        changelog.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    assert match is not None, "CHANGELOG.md must start with a versioned entry"
    assert match.group(1) == clinic_rag.__version__


def test_changelog_records_the_published_release() -> None:
    changelog = ROOT / "CHANGELOG.md"
    text = changelog.read_text(encoding="utf-8")
    top = text.split("## [0.1.0]", 1)[1].split("\n## ", 1)[0]
    assert "not published" not in top.lower()
    assert "**published** on github releases" in top.lower()


def test_ui_package_version_matches_package_when_present() -> None:
    package_json = ROOT / "ui" / "package.json"
    if not package_json.exists():
        return
    payload = json.loads(package_json.read_text(encoding="utf-8"))
    assert payload["version"] == clinic_rag.__version__
