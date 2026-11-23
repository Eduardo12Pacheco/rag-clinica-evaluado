"""Real stdio subprocess transport and stdout cleanliness (S45, S58, T14)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters

pytestmark = pytest.mark.anyio

ROOT = Path(__file__).resolve().parents[3]

INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "t14-probe", "version": "0.1.0"},
    },
}


def _env(home: Path) -> dict[str, str]:
    return {
        **os.environ,
        "CLINIC_HOME": str(home),
        "CLINIC_FAKE": "1",
        "PYTHONIOENCODING": "utf-8",
    }


async def test_stdio_subprocess_lists_tools_and_answers(seeded_home: Path) -> None:
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "clinic_rag", "mcp", "serve"],
        env=_env(seeded_home),
        cwd=str(ROOT),
    )

    async with Client(parameters, raise_exceptions=True) as client:
        tools = await client.list_tools()
        answer = await client.call_tool(
            "answer_clinic_question",
            {"question": "¿Cuánto cuesta la limpieza dental?"},
        )

    assert {tool.name for tool in tools.tools} == {
        "search_clinic_knowledge",
        "answer_clinic_question",
        "list_documents",
    }
    assert answer.is_error is False
    assert "$40.00" in answer.structured_content["answer"]  # type: ignore[index]


def test_raw_jsonrpc_stdout_stays_clean_and_logs_go_to_stderr(seeded_home: Path) -> None:
    payload = json.dumps(INITIALIZE)

    result = subprocess.run(
        [sys.executable, "-m", "clinic_rag", "mcp", "serve"],
        cwd=ROOT,
        env=_env(seeded_home),
        input=payload + "\n",
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    stdout_lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert stdout_lines, result.stderr
    first = json.loads(stdout_lines[0])
    assert first["jsonrpc"] == "2.0"
    assert first["id"] == 1
    assert first["result"]["serverInfo"]["name"] == "clinica-ceibo-knowledge"
    assert result.stderr.strip()
    assert "mcp.serve.start" in result.stderr
    # No log line ever leaks into stdout: every stdout line is JSON-RPC.
    for line in stdout_lines:
        assert "mcp.serve.start" not in line
