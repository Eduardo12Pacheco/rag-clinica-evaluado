"""``clinic-rag ui build`` command contract (T16)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from typer.testing import CliRunner

from clinic_rag.adapters.cli.commands import ui as ui_module
from clinic_rag.adapters.cli.main import app

runner = CliRunner()


def test_help_lists_the_build_command() -> None:
    result = runner.invoke(app, ["ui", "--help"])
    assert result.exit_code == 0, result.stdout
    assert "build" in result.stdout
    assert "pnpm" in result.stdout.lower() or "UI" in result.stdout


def test_build_runs_frozen_install_then_build(monkeypatch: Any, tmp_path: Path) -> None:
    source = tmp_path / "ui"
    source.mkdir()
    (source / "package.json").write_text("{}", encoding="utf-8")
    calls: list[list[str]] = []

    def fake_run(command: list[str], *, check: bool = False) -> subprocess.CompletedProcess[str]:
        assert check is False
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(ui_module, "ui_source_dir", lambda: source)
    monkeypatch.setattr(ui_module.shutil, "which", lambda name: f"/usr/local/bin/{name}")
    monkeypatch.setattr(ui_module.subprocess, "run", fake_run)

    result = runner.invoke(app, ["ui", "build"])

    assert result.exit_code == 0, result.output
    assert calls == [
        ["/usr/local/bin/pnpm", "--dir", str(source), "install", "--frozen-lockfile"],
        ["/usr/local/bin/pnpm", "--dir", str(source), "build"],
    ]


def test_build_fails_cleanly_without_pnpm(monkeypatch: Any, tmp_path: Path) -> None:
    source = tmp_path / "ui"
    source.mkdir()
    (source / "package.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(ui_module, "ui_source_dir", lambda: source)
    monkeypatch.setattr(ui_module.shutil, "which", lambda name: None)
    monkeypatch.setattr(
        ui_module.subprocess,
        "run",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not run pnpm")),
    )

    result = runner.invoke(app, ["ui", "build"])

    assert result.exit_code == 3
    assert "pnpm is required" in result.output


def test_build_fails_cleanly_outside_a_source_checkout(monkeypatch: Any, tmp_path: Path) -> None:
    monkeypatch.setattr(ui_module, "ui_source_dir", lambda: tmp_path / "missing")
    result = runner.invoke(app, ["ui", "build"])
    assert result.exit_code == 3
    assert "not found" in result.output


def test_build_propagates_pnpm_failure(monkeypatch: Any, tmp_path: Path) -> None:
    source = tmp_path / "ui"
    source.mkdir()
    (source / "package.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(ui_module, "ui_source_dir", lambda: source)
    monkeypatch.setattr(ui_module.shutil, "which", lambda name: f"/usr/local/bin/{name}")
    monkeypatch.setattr(
        ui_module.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, 1),
    )

    result = runner.invoke(app, ["ui", "build"])

    assert result.exit_code == 3
    assert "UI build failed" in result.output
