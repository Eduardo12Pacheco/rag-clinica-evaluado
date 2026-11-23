"""Regression tests for the repository secret-scanning configuration."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

# Commit 3b15653 embedded the public SHA-256 checksum of the ONNX tokenizer file
# in a dict keyed TOKENIZER_PATH; gitleaks' generic-api-key rule treated it as a
# credential. The literal was split in 5615ad4, but history is immutable, so the
# false positive stays ignored by fingerprint (see .gitleaksignore).
HISTORICAL_FALSE_POSITIVE = (
    "3b156539e5966ff7b6c351f37136c95279ef62aa:"
    "src/clinic_rag/adapters/rerank/model_store.py:generic-api-key:38"
)


def test_historical_checksum_fingerprint_is_ignored() -> None:
    ignore = (ROOT / ".gitleaksignore").read_text(encoding="utf-8").splitlines()
    assert HISTORICAL_FALSE_POSITIVE in ignore


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks is not installed")
@pytest.mark.skipif(not (ROOT / ".git").exists(), reason="not a git checkout")
def test_gitleaks_full_history_reports_no_leaks() -> None:
    executable = shutil.which("gitleaks")
    assert executable is not None
    result = subprocess.run(  # noqa: S603 - argv is fixed; the binary is resolved above
        [executable, "detect", "--redact", "--source", "."],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
