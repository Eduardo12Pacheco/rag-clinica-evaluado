"""``clinic-rag audit``: hash-chain verification and tail (S53, T11)."""

from __future__ import annotations

from typing import Annotated

import typer
from rich.console import Console
from rich.table import Column, Table

from clinic_rag.adapters.cli.commands._shared import ContainerFactory

console = Console(width=200)


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``audit`` command group on the root app."""
    audit_app = typer.Typer(help="Verify and inspect the append-only audit chain.")
    app.add_typer(audit_app, name="audit")

    @audit_app.command("verify")
    def verify(ctx: typer.Context) -> None:
        """Recompute the whole hash chain and report the first tampered row."""
        with container(ctx) as instance:
            status = instance.audit.verify()
        if status.ok:
            typer.echo(f"Cadena íntegra · {status.events} eventos")
            return
        typer.echo(f"Cadena alterada en el evento #{status.first_bad_seq}", err=True)
        raise typer.Exit(1)

    @audit_app.command("tail")
    def tail(
        ctx: typer.Context,
        lines: Annotated[
            int, typer.Option("-n", "--lines", help="Number of trailing events.")
        ] = 20,
    ) -> None:
        """Print the most recent audit events."""
        with container(ctx) as instance:
            events = instance.audit.list(None)
        selected = events[-max(1, lines) :]
        if not selected:
            typer.echo("no audit events")
            return
        table = Table(
            Column("Seq", no_wrap=True, justify="right"),
            Column("Time", no_wrap=True),
            Column("Actor", no_wrap=True),
            Column("Event", no_wrap=True),
            Column("Subject", no_wrap=True),
            Column("Hash", no_wrap=True),
        )
        for event in selected:
            table.add_row(
                str(event.seq),
                event.ts,
                event.actor,
                event.event,
                event.subject or "-",
                event.hash[:12],
            )
        console.print(table, crop=False)


__all__ = ["register"]
