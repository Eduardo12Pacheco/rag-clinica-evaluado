"""CLI ``doctor`` and generated ``config docs`` / graph docs drift (T11)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from clinic_rag.adapters.cli.commands.config import render_configuration_docs
from clinic_rag.adapters.cli.main import app

runner = CliRunner()


def _invoke(home: Path, *args: str):
    return runner.invoke(app, ["--home", str(home), "--fake", *args])


@pytest.fixture(scope="module")
def seeded_home(tmp_path_factory: pytest.TempPathFactory) -> Path:
    home = tmp_path_factory.mktemp("doctor-home")
    result = _invoke(home, "seed")
    assert result.exit_code == 0, result.output + str(result.exception)
    return home


def test_doctor_offline_passes_on_a_seeded_fake_home(seeded_home: Path) -> None:
    result = _invoke(seeded_home, "doctor", "--offline", "--json")

    assert result.exit_code == 0, result.output + str(result.exception)
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    names = {check["name"] for check in payload["checks"]}
    assert {"python", "sqlite", "sqlite_vec", "migrations", "embeddings", "ports"} <= names
    checks = {check["name"]: check for check in payload["checks"]}
    assert checks["frozen"]["status"] == "ok"
    assert checks["frozen"]["detail"] == "false"


def test_doctor_text_output_reports_ok(seeded_home: Path) -> None:
    result = _invoke(seeded_home, "doctor", "--offline")

    assert result.exit_code == 0, result.output + str(result.exception)
    assert "doctor: ok" in result.output


def test_doctor_treats_a_missing_ui_as_a_warning(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["--home", str(tmp_path), "--fake", "doctor", "--offline", "--json"],
        env={"CLINIC_UI_DIR": str(tmp_path / "no-ui")},
    )

    assert result.exit_code == 0, result.output + str(result.exception)
    checks = {item["name"]: item for item in json.loads(result.stdout)["checks"]}
    assert checks["ui"]["status"] == "warning"
    assert checks["embeddings"]["status"] == "warning"


def test_config_docs_check_is_current_for_the_committed_file() -> None:
    result = _invoke(Path.cwd(), "config", "docs", "--check")

    assert result.exit_code == 0, result.output + str(result.exception)
    assert "up to date" in result.output


def test_config_docs_write_and_detect_drift(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    written = _invoke(tmp_path, "config", "docs", "--write", "docs/CONFIGURATION.md")

    assert written.exit_code == 0, written.output + str(written.exception)
    assert (tmp_path / "docs" / "CONFIGURATION.md").read_text(encoding="utf-8") == (
        render_configuration_docs()
    )
    assert _invoke(tmp_path, "config", "docs", "--check").exit_code == 0

    (tmp_path / "docs" / "CONFIGURATION.md").write_text("stale\n", encoding="utf-8")
    drifted = _invoke(tmp_path, "config", "docs", "--check")
    assert drifted.exit_code == 4
    assert "out of date" in drifted.output


def test_config_docs_prints_without_flags() -> None:
    result = _invoke(Path.cwd(), "config", "docs")

    assert result.exit_code == 0
    assert "CLINIC_FAKE" in result.output
