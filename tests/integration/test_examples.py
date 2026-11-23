"""Bundled examples run against the fake profile (S2, T11)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"


def _run(name: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "CLINIC_FAKE": "1", "PYTHONIOENCODING": "utf-8"}
    return subprocess.run(  # noqa: S603 - fixed local example paths
        [sys.executable, str(EXAMPLES / name)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )


@pytest.mark.parametrize("name", ["01_sdk_ask.py", "02_langchain_retriever.py", "03_mcp_client.py"])
def test_examples_exit_zero(name: str) -> None:
    result = _run(name)

    assert result.returncode == 0, result.stdout + result.stderr


def test_sdk_example_prints_a_cited_answer() -> None:
    result = _run("01_sdk_ask.py")

    assert "status: answered" in result.stdout
    assert "08:00" in result.stdout
    assert "[1]" in result.stdout


def test_mcp_example_prints_the_tools_and_one_answer() -> None:
    result = _run("03_mcp_client.py")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "search_clinic_knowledge" in result.stdout
    assert "answer_clinic_question" in result.stdout
    assert "list_documents" in result.stdout
    assert "status: answered" in result.stdout
    assert "[1]" in result.stdout
