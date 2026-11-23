"""``clinic-rag users``: operator accounts and role-bound API keys (D23, T15)."""

from __future__ import annotations

import getpass
import os
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from clinic_rag.adapters.cli.commands._shared import ContainerFactory
from clinic_rag.adapters.storage.auth_repo import OPERATOR_ROLES, UserExistsError
from clinic_rag.domain.errors import ClinicRagError

console = Console(width=200)
users_app = typer.Typer(help="Operator accounts and role-bound API keys.")
apikey_app = typer.Typer(help="Create, list and revoke API keys.")


def _read_password(password_env: str | None) -> str:
    if password_env:
        value = os.environ.get(password_env, "")
        if not value:
            typer.echo(f"error: environment variable {password_env} is empty", err=True)
            raise typer.Exit(2)
        return value
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        typer.echo("error: passwords do not match", err=True)
        raise typer.Exit(2)
    return password


def register(app: typer.Typer, *, container: ContainerFactory) -> None:  # noqa: PLR0915
    """Register the ``users`` command group on the root app."""
    app.add_typer(users_app, name="users")
    users_app.add_typer(apikey_app, name="apikey")

    @users_app.command("add")
    def add(
        ctx: typer.Context,
        username: Annotated[str, typer.Argument(help="Operator username.")],
        role: Annotated[
            str, typer.Option("--role", help="recepcion, clinician or admin.")
        ] = "recepcion",
        password_env: Annotated[
            str | None,
            typer.Option(
                "--password-env",
                help="Read the password from this environment variable instead of prompting.",
            ),
        ] = None,
    ) -> None:
        """Create a local operator account."""
        if role not in OPERATOR_ROLES:
            typer.echo(f"error: invalid role {role!r}", err=True)
            raise typer.Exit(2)
        password = _read_password(password_env)
        try:
            with container(ctx) as instance:
                record = instance.auth.create_user(username, role, password)  # type: ignore[arg-type]
        except UserExistsError as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(1) from exc
        except (ClinicRagError, ValueError) as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"created {record.username} ({record.role})")

    @users_app.command("list")
    def list_users(ctx: typer.Context) -> None:
        """List local operator accounts."""
        with container(ctx) as instance:
            records = instance.auth.list_users()
        table = Table("Usuario", "Rol", "Activo", "Creado")
        for record in records:
            table.add_row(
                record.username,
                record.role,
                "no" if record.disabled else "sí",
                record.created_at,
            )
        console.print(table, crop=False)
        typer.echo(f"users: {len(records)}")

    @apikey_app.command("create")
    def apikey_create(
        ctx: typer.Context,
        name: Annotated[str, typer.Option("--name", help="Human-readable key name.")],
        role: Annotated[str, typer.Option("--role", help="patient or operator.")],
    ) -> None:
        """Create a role-bound API key; the raw key is printed once."""
        if role not in {"patient", "operator"}:
            typer.echo(f"error: invalid role {role!r}", err=True)
            raise typer.Exit(2)
        with container(ctx) as instance:
            created = instance.auth.create_api_key(name, role)  # type: ignore[arg-type]
            instance.audit.append(
                "cli", "apikey.created", created.record.id, {"name": name, "role": role}
            )
        typer.echo(created.key)
        typer.echo(f"id: {created.record.id}", err=True)

    @apikey_app.command("list")
    def apikey_list(ctx: typer.Context) -> None:
        """List API keys without revealing their tokens."""
        with container(ctx) as instance:
            records = instance.auth.list_api_keys()
        table = Table("ID", "Nombre", "Rol", "Prefijo", "Revocada")
        for record in records:
            table.add_row(
                record.id, record.name, record.role, record.prefix, record.revoked_at or "-"
            )
        console.print(table, crop=False)
        typer.echo(f"keys: {len(records)}")

    @apikey_app.command("revoke")
    def apikey_revoke(
        ctx: typer.Context, key_id: Annotated[str, typer.Argument(help="API key id.")]
    ) -> None:
        """Revoke one API key."""
        with container(ctx) as instance:
            revoked = instance.auth.revoke_api_key(key_id)
            if revoked:
                instance.audit.append("cli", "apikey.revoked", key_id, {})
        if not revoked:
            typer.echo(f"error: API key {key_id!r} does not exist", err=True)
            raise typer.Exit(1)
        typer.echo(f"revoked {key_id}")


__all__ = ["register"]
