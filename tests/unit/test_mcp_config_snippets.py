"""MCP client configuration snippets (S46, T14)."""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from clinic_rag.adapters.cli.main import app
from clinic_rag.adapters.mcp.config_snippets import (
    CLIENTS,
    build_config_snippet,
    resolve_launch_command,
)
from clinic_rag.domain.models import Role

runner = CliRunner()
HOME = Path(tempfile.gettempdir()) / "clinic-rag-snippet-home"


@pytest.mark.parametrize("client", ["claude-desktop", "cursor", "vscode"])
def test_json_clients_produce_parseable_configuration(client: str) -> None:
    snippet = build_config_snippet(
        client=client,  # type: ignore[arg-type]
        home=HOME,
        role=Role.PATIENT,
    )

    payload = json.loads(snippet)
    if client == "vscode":
        entry = payload["servers"]["clinica-ceibo"]
        assert entry["type"] == "stdio"
    else:
        entry = payload["mcpServers"]["clinica-ceibo"]
    assert entry["command"]
    assert entry["args"][-2:] == ["--role", "patient"]
    assert entry["env"]["CLINIC_HOME"] == str(HOME)


def test_claude_code_stdio_command_separates_client_and_server_flags() -> None:
    snippet = build_config_snippet(client="claude-code", home=HOME)

    assert "claude mcp add --transport stdio clinica-ceibo -- " in snippet
    server_command = snippet.split(" -- ", 1)[1]
    # shutil.which returns clinic-rag.EXE on Windows, so the launcher suffix is optional.
    assert re.search(r"clinic[-_]rag(\.exe)? mcp serve", server_command, re.IGNORECASE)
    assert server_command.endswith("--role patient")


def test_claude_code_http_command_carries_the_url_and_header() -> None:
    snippet = build_config_snippet(
        client="claude-code",
        transport="http",
        home=HOME,
        url="http://127.0.0.1:24001/mcp",
    )

    assert "--transport http" in snippet
    assert "http://127.0.0.1:24001/mcp" in snippet
    assert "Authorization: Bearer" in snippet


@pytest.mark.parametrize("client", ["cursor", "vscode"])
def test_http_json_clients_use_the_url(client: str) -> None:
    payload = json.loads(
        build_config_snippet(
            client=client,  # type: ignore[arg-type]
            transport="http",
            home=HOME,
            url="http://127.0.0.1:24001/mcp",
        )
    )
    entry = payload["servers" if client == "vscode" else "mcpServers"]["clinica-ceibo"]
    assert entry["url"] == "http://127.0.0.1:24001/mcp"
    assert "Authorization" in json.dumps(entry)


def test_claude_desktop_http_is_documented_as_unsupported() -> None:
    with pytest.raises(ValueError, match="conectores"):
        build_config_snippet(client="claude-desktop", transport="http", home=HOME)


def test_generic_snippet_mentions_the_inspector_and_alternatives() -> None:
    snippet = build_config_snippet(client="generic", home=HOME)

    assert "npx @modelcontextprotocol/inspector" in snippet
    assert "python -m clinic_rag mcp serve" in snippet
    assert "uvx --from" in snippet


def test_operator_role_is_reflected_in_the_launch_arguments() -> None:
    snippet = build_config_snippet(client="claude-code", home=HOME, role=Role.OPERATOR)

    assert snippet.endswith("--role operator")
    assert set(CLIENTS) == {"claude-desktop", "claude-code", "cursor", "vscode", "generic"}


def test_resolve_launch_command_falls_back_to_the_module() -> None:
    command, args = resolve_launch_command()

    assert command
    assert args in (["mcp", "serve"], ["-m", "clinic_rag", "mcp", "serve"])


@pytest.mark.parametrize("client", ["claude-desktop", "cursor", "vscode"])
def test_cli_config_prints_parseable_json(client: str, tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["--fake", "--home", str(tmp_path), "mcp", "config", "--client", client],
    )

    assert result.exit_code == 0, result.stdout + str(result.exception)
    json.loads(result.stdout)


def test_cli_config_prints_the_claude_code_command(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["--fake", "--home", str(tmp_path), "mcp", "config", "--client", "claude-code"],
    )

    assert result.exit_code == 0, result.stdout + str(result.exception)
    assert " -- " in result.stdout
    assert "mcp serve" in result.stdout.split(" -- ", 1)[1]


def test_cli_config_rejects_claude_desktop_http(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "--fake",
            "--home",
            str(tmp_path),
            "mcp",
            "config",
            "--client",
            "claude-desktop",
            "--transport",
            "http",
        ],
    )

    assert result.exit_code == 2
    assert "conectores" in result.stderr
