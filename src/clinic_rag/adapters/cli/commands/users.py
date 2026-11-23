"""``clinic-rag users`` registration placeholder (completed by T15).

Operator accounts and API keys depend on migration ``0002_auth`` which ships with
the REST API task. T11 registers the command surface so the CLI contract is
stable, but each subcommand explains that it is not available yet instead of
silently pretending to create credentials.
"""

from __future__ import annotations

from typing import Annotated

import typer

from clinic_rag.adapters.cli.commands._shared import ContainerFactory

UNAVAILABLE = (
    "operator accounts and API keys arrive with the REST API task (migration 0002_auth); "
    "this command is not available yet"
)


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``users`` command group and its not-yet-available commands."""
    del container
    users_app = typer.Typer(help="Operator accounts and API keys (available after T15).")
    app.add_typer(users_app, name="users")

    @users_app.command("add")
    def add(
        username: Annotated[str, typer.Argument(help="Operator username.")],
        role: Annotated[
            str, typer.Option("--role", help="recepcion, clinician or admin.")
        ] = "recepcion",
    ) -> None:
        """Create a local operator account."""
        del username, role
        typer.echo(f"error: {UNAVAILABLE}", err=True)
        raise typer.Exit(2)

    @users_app.command("list")
    def list_users() -> None:
        """List local operator accounts."""
        typer.echo(f"error: {UNAVAILABLE}", err=True)
        raise typer.Exit(2)

    @users_app.command("apikey")
    def apikey() -> None:
        """Create or revoke role-bound API keys."""
        typer.echo(f"error: {UNAVAILABLE}", err=True)
        raise typer.Exit(2)


__all__ = ["register"]
