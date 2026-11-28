"""``clinic-rag seed``: migrate, ingest the bundled KB and embed it (S43, T11)."""

from __future__ import annotations

import os
import secrets
import string
from datetime import timedelta
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

import clinic_rag
from clinic_rag.adapters.cli.commands._shared import ContainerFactory, merge_reports
from clinic_rag.adapters.storage.auth_repo import ensure_demo_users
from clinic_rag.adapters.storage.clock import SteppingClock
from clinic_rag.application.ports import DocumentFilters
from clinic_rag.domain.errors import ClinicRagError
from clinic_rag.domain.models import Role

console = Console(width=200)
SAMPLE_DATA = Path(clinic_rag.__file__).parent / "sample_data"
PASSWORD_ALPHABET = string.ascii_letters + string.digits
DEMO_INGEST_STEP = timedelta(minutes=2)


def demo_credentials() -> list[tuple[str, str]]:
    """Return the three demo users with random passwords (shown once)."""
    return [
        (username, "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(16)))
        for username in ("recepcion", "clinician", "admin")
    ]


def _demo_passwords_from_env() -> dict[str, str] | None:
    """Parse ``CLINIC_E2E_PASSWORDS=user=pw,user=pw`` (tests and e2e only)."""
    raw = os.environ.get("CLINIC_E2E_PASSWORDS", "").strip()
    if not raw:
        return None
    parsed: dict[str, str] = {}
    for item in raw.split(","):
        username, _, password = item.partition("=")
        if username.strip() and password:
            parsed[username.strip()] = password
    return parsed or None


def _sample_document_count() -> int:
    """Count the Markdown documents ``seed`` ingests (used to space demo times)."""
    return sum(
        1
        for folder in ("kb", "kb-internal")
        for path in (SAMPLE_DATA / folder).rglob("*.md")
        if path.is_file()
    )


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``seed`` command on the root app."""

    @app.command("seed")
    def seed(
        ctx: typer.Context,
        demo_users: Annotated[
            bool,
            typer.Option("--demo-users", help="Print the three demo credentials once."),
        ] = False,
        no_embed: Annotated[
            bool,
            typer.Option(
                "--no-embed",
                help="Skip the extra embedding-coverage pass (ingestion still embeds).",
            ),
        ] = False,
    ) -> None:
        """Load the bundled public and internal knowledge base into this home."""
        try:
            with container(ctx) as instance:
                document_count = _sample_document_count()
                ingest_clock = SteppingClock(
                    instance.clock.now() - DEMO_INGEST_STEP * (document_count - 1),
                    DEMO_INGEST_STEP,
                )
                report = merge_reports(
                    instance.ingest.ingest_path(SAMPLE_DATA / "kb", clock=ingest_clock),
                    instance.ingest.ingest_path(SAMPLE_DATA / "kb-internal", clock=ingest_clock),
                )
                embedded = instance.retrieval.ensure_embeddings() if not no_embed else 0
                profile = instance.embeddings.profile
                missing = len(instance.document_store.missing_embeddings(profile))
                documents = instance.document_store.list_documents(
                    DocumentFilters(role=Role.OPERATOR)
                )
                chunks = instance.lexical.count()
        except ClinicRagError as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(1) from exc
        typer.echo(
            f"added {report.added} · updated {report.updated} · "
            f"unchanged {report.unchanged} · quarantined {report.quarantined} · "
            f"failed {report.failed}"
        )
        typer.echo(f"documents: {len(documents)}")
        typer.echo(f"chunks: {chunks}")
        typer.echo(f"embedded: {chunks - missing}")
        if embedded:
            typer.echo(f"newly embedded: {embedded}")
        if no_embed and missing:
            typer.echo(
                f"warning: {missing} chunks still lack vectors; run clinic-rag index embed",
                err=True,
            )
        if demo_users:
            provided = _demo_passwords_from_env()
            credentials = ensure_demo_users(instance.auth, provided)
            typer.echo("")
            typer.echo("demo users (passwords shown once):")
            table = Table("Usuario", "Contraseña")
            for username, password in credentials.items():
                table.add_row(username, password)
            console.print(table, crop=False)
        raise typer.Exit(1 if report.failed else 0)


__all__ = ["demo_credentials", "register"]
