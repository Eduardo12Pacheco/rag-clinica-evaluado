"""stdout stays machine-readable: logs and JSON-RPC never mix (S58, T11 stub)."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

from clinic_rag.config import Settings
from clinic_rag.logging import configure_logging, get_logger

ROOT = Path(__file__).resolve().parents[2]


def test_version_json_prints_exactly_one_json_document_on_stdout() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "clinic_rag", "version", "--json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert len(lines) == 1
    assert json.loads(lines[0])["version"] == "0.1.0"


def test_structured_logging_writes_only_to_the_configured_stderr_stream() -> None:
    buffer = io.StringIO()
    configure_logging(Settings(log_format="json"), stream=buffer)
    get_logger("test").info("stdio.probe", answer_length=2)

    payload = json.loads(buffer.getvalue().strip())
    assert payload["event"] == "stdio.probe"
    assert payload["answer_length"] == 2
