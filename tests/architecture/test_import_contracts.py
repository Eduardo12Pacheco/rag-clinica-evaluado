"""Architecture contracts (S54): import-linter must keep the hexagon clean."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_import_linter_contracts() -> None:
    uv = shutil.which("uv")
    assert uv is not None, "uv must be installed to run the architecture contracts"
    result = subprocess.run(  # noqa: S603 - absolute path, static arguments
        [uv, "run", "lint-imports"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert result.returncode == 0, f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    assert "Contracts: 3 kept, 0 broken." in result.stdout
