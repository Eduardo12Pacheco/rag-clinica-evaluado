"""The third-party inventory matches the runtime closure of ``uv.lock`` (S70)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import check_third_party  # noqa: E402  (script module, not part of the package)

LOCK = ROOT / "uv.lock"
INVENTORY = ROOT / "docs" / "THIRD_PARTY.md"


def test_runtime_closure_excludes_dev_and_build_groups() -> None:
    closure = check_third_party.load_runtime_packages(LOCK)

    assert {"fastapi", "langgraph", "mcp", "sqlite-vec", "pydantic"} <= set(closure)
    assert "pytest" not in closure
    assert "hypothesis" not in closure
    assert "pyinstaller" not in closure
    assert len(closure) > 80


def test_inventory_covers_every_runtime_package_with_exact_version() -> None:
    report = check_third_party.check(LOCK, INVENTORY)

    assert report.ok, "\n".join(report.errors)
    assert len(report.runtime_packages) > 80


def test_copyleft_detection_accepts_permissive_and_flags_gpl() -> None:
    assert check_third_party.is_copyleft("GPL-3.0-only")
    assert check_third_party.is_copyleft("AGPL-3.0")
    assert check_third_party.is_copyleft("LGPL-2.1-or-later")
    assert not check_third_party.is_copyleft("MIT")
    assert not check_third_party.is_copyleft("Apache-2.0 OR MIT")
    assert not check_third_party.is_copyleft("BSD-3-Clause AND 0BSD AND MIT")


def test_missing_runtime_row_is_reported(tmp_path: Path) -> None:
    text = INVENTORY.read_text(encoding="utf-8")
    text = text.replace("| `fastapi` |", "| `fastapi-renamed` |", 1)
    broken = tmp_path / "THIRD_PARTY.md"
    broken.write_text(text, encoding="utf-8")

    report = check_third_party.check(LOCK, broken)

    assert not report.ok
    assert any("fastapi" in error and "missing" in error for error in report.errors)


def test_pinned_download_hashes_are_documented() -> None:
    text = INVENTORY.read_text(encoding="utf-8")

    for digest in (
        "62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626",
        "6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b",
        "1825907d6c1a9001ff78124780bbde20a614a8c3df3b63409cf3c72c6fe5c8b4",
    ):
        assert digest in text


def test_cli_exits_zero() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/check_third_party.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "third-party: ok" in result.stdout


@pytest.mark.parametrize("name", ["colorama", "pywin32", "tzdata", "httpx2-jsfetch"])
def test_platform_specific_licenses_have_a_pinned_fallback(name: str) -> None:
    assert name in check_third_party.KNOWN_LICENSES
    assert check_third_party.license_for(name) == check_third_party.KNOWN_LICENSES[name]
