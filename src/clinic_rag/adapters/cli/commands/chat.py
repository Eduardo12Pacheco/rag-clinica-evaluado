"""``clinic-rag chat``: interactive terminal session or scripted replay (T11)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, cast

import typer
from rich.console import Console

from clinic_rag.adapters.cli.commands._shared import (
    ContainerFactory,
    container_for,
    current_settings,
)
from clinic_rag.adapters.cli.render import render_answer
from clinic_rag.bootstrap import Container
from clinic_rag.domain.errors import ClinicRagError, NotSeeded
from clinic_rag.domain.models import Role

console = Console(width=200)
EXIT_COMMANDS = {"/salir", "/exit", "/quit", "salir", "exit", "quit"}
ROLE_COMMAND_PARTS = 2


def _apply_command(line: str, state: dict[str, object]) -> bool:
    """Apply a ``/command`` line; return True when it was a command."""
    parts = line.split()
    command = parts[0].lower()
    if command == "/role" and len(parts) == ROLE_COMMAND_PARTS:
        state["role"] = Role(parts[1])
        console.print(f"[dim]role: {parts[1]}[/dim]")
        return True
    if command == "/trace":
        state["trace"] = not bool(state["trace"])
        console.print(f"[dim]trace: {'on' if state['trace'] else 'off'}[/dim]")
        return True
    return False


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``chat`` command on the root app."""

    @app.command("chat")
    def chat(
        ctx: typer.Context,
        role: Annotated[
            str, typer.Option("--role", help="Retrieval role: patient or operator.")
        ] = "patient",
        script: Annotated[
            Path | None,
            typer.Option("--script", help="Replay a script file instead of prompting."),
        ] = None,
    ) -> None:
        """Chat with the assistant, showing guard decisions, citations and traces."""
        try:
            state: dict[str, object] = {"role": Role(role), "trace": False}
        except ValueError as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(2) from exc
        try:
            with container_for(current_settings(ctx)) as instance:
                if instance.document_store.count_documents() == 0:
                    raise NotSeeded(
                        "No documents are indexed in this data directory. Ejecute clinic-rag seed."
                    )
                conversation_id = f"chat-{instance.ids.new_run_id()}"
                if script is None:
                    _interactive(instance, state, conversation_id)
                else:
                    _replay(instance, state, conversation_id, script)
        except NotSeeded as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(3) from exc
        except (ClinicRagError, OSError, ValueError) as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(1) from exc


def _ask(instance: Container, state: dict[str, object], conversation_id: str, line: str) -> None:
    role = cast(Role, state["role"])
    answer = instance.runner.run(
        line,
        role=role,
        conversation_id=conversation_id,
        channel="cli",
    )
    stored = instance.traces.get(answer.trace_id) if state["trace"] else None
    render_answer(answer, trace=stored, show_trace=bool(state["trace"]))


def _replay(
    instance: Container, state: dict[str, object], conversation_id: str, path: Path
) -> None:
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        console.print(f"[bold]tú>[/bold] {line}")
        if line.lower() in EXIT_COMMANDS:
            break
        if line.startswith("/") and _apply_command(line, state):
            continue
        _ask(instance, state, conversation_id, line)


def _interactive(instance: Container, state: dict[str, object], conversation_id: str) -> None:
    console.print(
        "[dim]Escriba su pregunta. /role patient|operator, /trace, /salir. "
        "Clínica ficticia con datos sintéticos.[/dim]"
    )
    while True:
        try:
            line = typer.prompt("tú").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if not line:
            continue
        if line.lower() in EXIT_COMMANDS:
            return
        if line.startswith("/") and _apply_command(line, state):
            continue
        try:
            _ask(instance, state, conversation_id, line)
        except ClinicRagError as exc:
            console.print(f"[red]error: {exc}[/red]")


__all__ = ["register"]
