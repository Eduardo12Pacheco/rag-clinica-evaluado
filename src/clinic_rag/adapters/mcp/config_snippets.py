"""Ready-to-paste MCP client configuration snippets (S46, D25)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any, Literal

from clinic_rag.domain.models import Role

ClientName = Literal["claude-desktop", "claude-code", "cursor", "vscode", "generic"]
TransportName = Literal["stdio", "http"]

CLIENTS: tuple[ClientName, ...] = (
    "claude-desktop",
    "claude-code",
    "cursor",
    "vscode",
    "generic",
)
SERVER_NAME = "clinica-ceibo"
DEFAULT_HTTP_URL = "http://127.0.0.1:24001/mcp"
API_KEY_PLACEHOLDER = "<CLINIC_API_KEY>"


def resolve_launch_command() -> tuple[str, list[str]]:
    """Return the best command to launch this installation (D25)."""
    executable = shutil.which("clinic-rag")
    if executable:
        return executable, ["mcp", "serve"]
    return sys.executable, ["-m", "clinic_rag", "mcp", "serve"]


def _stdio_payload(
    *,
    command: str,
    args: list[str],
    home: Path,
) -> dict[str, Any]:
    return {
        "command": command,
        "args": args,
        "env": {"CLINIC_HOME": str(home)},
    }


def _json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def build_config_snippet(  # noqa: PLR0911, PLR0913 - client matrix
    *,
    client: ClientName,
    transport: TransportName = "stdio",
    role: Role = Role.PATIENT,
    home: Path,
    url: str = DEFAULT_HTTP_URL,
    command: str | None = None,
    base_args: list[str] | None = None,
) -> str:
    """Render one client snippet; JSON clients return valid JSON text."""
    launch, launch_args = resolve_launch_command()
    executable = command or launch
    args = [*(base_args if base_args is not None else launch_args), "--role", role.value]
    if client == "claude-desktop":
        if transport == "http":
            raise ValueError(
                "Claude Desktop añade servidores HTTP desde su interfaz de conectores, "
                "no desde claude_desktop_config.json."
            )
        return _json(
            {"mcpServers": {SERVER_NAME: _stdio_payload(command=executable, args=args, home=home)}}
        )
    if client == "cursor":
        if transport == "http":
            payload: dict[str, Any] = {
                "url": url,
                "headers": {"Authorization": f"Bearer {API_KEY_PLACEHOLDER}"},
            }
        else:
            payload = _stdio_payload(command=executable, args=args, home=home)
        return _json({"mcpServers": {SERVER_NAME: payload}})
    if client == "vscode":
        if transport == "http":
            payload = {
                "type": "http",
                "url": url,
                "headers": {"Authorization": f"Bearer {API_KEY_PLACEHOLDER}"},
            }
        else:
            payload = {"type": "stdio", **_stdio_payload(command=executable, args=args, home=home)}
        return _json({"servers": {SERVER_NAME: payload}})
    if client == "claude-code":
        if transport == "http":
            return (
                "claude mcp add --transport http "
                f"{SERVER_NAME} {url} --header "
                f'"Authorization: Bearer {API_KEY_PLACEHOLDER}"'
            )
        joined = " ".join([executable, *args])
        return f"claude mcp add --transport stdio {SERVER_NAME} -- {joined}"
    if transport == "http":
        return (
            "MCP Inspector (HTTP):\n"
            f"npx @modelcontextprotocol/inspector --transport http {url}\n\n"
            "El transporte HTTP exige una clave de API con rol patient u operator."
        )
    joined = " ".join([executable, *args])
    return (
        "MCP Inspector:\n"
        f"npx @modelcontextprotocol/inspector {joined}\n\n"
        "Alternativas de lanzamiento:\n"
        f"uvx --from <wheel-url> clinic-rag mcp serve --role {role.value}\n"
        f"python -m clinic_rag mcp serve --role {role.value}"
    )


__all__ = [
    "API_KEY_PLACEHOLDER",
    "CLIENTS",
    "DEFAULT_HTTP_URL",
    "SERVER_NAME",
    "build_config_snippet",
    "resolve_launch_command",
]
