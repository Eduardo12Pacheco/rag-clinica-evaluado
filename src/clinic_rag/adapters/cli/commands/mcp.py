"""``clinic-rag mcp``: role-bound MCP server and client configuration (S45, S46)."""

from __future__ import annotations

from typing import Annotated, cast

import anyio
import typer
from mcp import Client
from mcp.server import MCPServer

from clinic_rag.adapters.cli.commands._shared import container_for, current_settings
from clinic_rag.adapters.mcp.config_snippets import (
    CLIENTS,
    DEFAULT_HTTP_URL,
    TransportName,
    build_config_snippet,
)
from clinic_rag.adapters.mcp.server import build_mcp_server
from clinic_rag.application.facade import ClinicRag
from clinic_rag.domain.errors import ClinicRagError
from clinic_rag.domain.models import Role
from clinic_rag.logging import get_logger

mcp_app = typer.Typer(
    help="Serve the clinic knowledge base over MCP or print client configuration.",
    no_args_is_help=True,
)

EXPECTED_TOOLS = {"search_clinic_knowledge", "answer_clinic_question", "list_documents"}
log = get_logger("clinic_rag.mcp")


def _parse_role(value: str) -> Role:
    try:
        return Role(value)
    except ValueError as exc:
        typer.echo("error: --role must be 'patient' or 'operator'", err=True)
        raise typer.Exit(2) from exc


def _parse_transport(value: str) -> TransportName:
    if value not in {"stdio", "http"}:
        typer.echo("error: --transport must be 'stdio' or 'http'", err=True)
        raise typer.Exit(2)
    return cast(TransportName, value)


async def _selftest(server: MCPServer) -> list[str]:
    async with Client(server, raise_exceptions=True) as client:
        tools = await client.list_tools()
        names = sorted(tool.name for tool in tools.tools)
        if set(names) != EXPECTED_TOOLS:
            raise RuntimeError(f"unexpected tools: {names}")
        documents = await client.call_tool("list_documents", {})
        if documents.is_error:
            raise RuntimeError("list_documents failed during selftest")
    return names


@mcp_app.command("serve")
def mcp_serve(  # noqa: PLR0913, PLR0917 - CLI surface
    ctx: typer.Context,
    transport: Annotated[
        str,
        typer.Option("--transport", help="stdio (default) or streamable HTTP."),
    ] = "stdio",
    role: Annotated[
        str,
        typer.Option("--role", help="Fixed retrieval role: patient (default) or operator."),
    ] = "patient",
    host: Annotated[
        str,
        typer.Option("--host", help="Bind host for the streamable HTTP transport."),
    ] = "127.0.0.1",
    port: Annotated[
        int,
        typer.Option("--port", help="Bind port for the streamable HTTP transport."),
    ] = 24001,
    selftest: Annotated[
        bool,
        typer.Option("--selftest", help="Start the server in-process and list its tools."),
    ] = False,
) -> None:
    """Serve the read-only clinic tools over MCP (stdout stays pure JSON-RPC)."""
    selected_transport = _parse_transport(transport)
    selected_role = _parse_role(role)
    if selected_role is Role.OPERATOR and selected_transport == "stdio":
        typer.echo(
            "warning: operator role over stdio exposes internal documents; "
            "use it only from a trusted local client.",
            err=True,
        )
    settings = current_settings(ctx)
    try:
        with container_for(settings) as container:
            server = build_mcp_server(ClinicRag(container), role=selected_role)
            if selftest:
                names = anyio.run(_selftest, server)
                typer.echo("ok")
                typer.echo(f"tools: {', '.join(names)}", err=True)
                return
            log.info(
                "mcp.serve.start",
                transport=selected_transport,
                role=selected_role.value,
                host=host,
                port=port,
            )
            if selected_transport == "http":
                server.run(
                    "streamable-http",
                    host=host,
                    port=port,
                    streamable_http_path="/mcp",
                )
            else:
                server.run("stdio")
    except ClinicRagError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(3) from exc


@mcp_app.command("config")
def mcp_config(
    ctx: typer.Context,
    client: Annotated[
        str,
        typer.Option("--client", help=f"One of: {', '.join(CLIENTS)}."),
    ] = "claude-desktop",
    transport: Annotated[
        str,
        typer.Option("--transport", help="stdio (default) or http."),
    ] = "stdio",
    role: Annotated[
        str,
        typer.Option("--role", help="Role baked into the snippet: patient or operator."),
    ] = "patient",
    url: Annotated[
        str,
        typer.Option("--url", help="Streamable HTTP endpoint for --transport http."),
    ] = DEFAULT_HTTP_URL,
) -> None:
    """Print a ready-to-paste client snippet (JSON clients emit valid JSON)."""
    if client not in CLIENTS:
        typer.echo(f"error: --client must be one of: {', '.join(CLIENTS)}", err=True)
        raise typer.Exit(2)
    selected_transport = _parse_transport(transport)
    selected_role = _parse_role(role)
    settings = current_settings(ctx)
    try:
        snippet = build_config_snippet(
            client=client,
            transport=selected_transport,
            role=selected_role,
            home=settings.data_dir,
            url=url,
        )
    except ValueError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(snippet)


__all__ = ["mcp_app"]
