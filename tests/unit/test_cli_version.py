"""CLI version command contract."""

from __future__ import annotations

import json
import subprocess
import sys

from typer.testing import CliRunner

from clinic_rag import __version__
from clinic_rag.adapters.cli.main import app

runner = CliRunner()


def test_version_plain() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_version_json() -> None:
    result = runner.invoke(app, ["version", "--json"])
    assert result.exit_code == 0
    assert json.loads(result.stdout) == {"version": __version__}


def test_module_invocation_json() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "clinic_rag", "version", "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {"version": __version__}
