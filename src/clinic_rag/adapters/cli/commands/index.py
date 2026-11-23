"""``clinic-rag index``: embed missing vectors, rebuild and report status (T8)."""

from __future__ import annotations

import json
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Column, Table

from clinic_rag.adapters.cli.commands._shared import ContainerFactory
from clinic_rag.application.ports import EmbeddingsPort
from clinic_rag.bootstrap import Container
from clinic_rag.domain.errors import ClinicRagError
from clinic_rag.domain.models import EmbeddingProfile

console = Console(width=200)


def _load_profile(
    instance: Container, profile_id: str, embeddings: EmbeddingsPort
) -> EmbeddingProfile:
    if profile_id == embeddings.profile.id:
        return embeddings.profile
    with instance.engine.connect() as conn:
        row = conn.exec_driver_sql(
            "SELECT provider, model, dim FROM embedding_profiles WHERE id = ?",
            (profile_id,),
        ).fetchone()
    if row is None:
        raise typer.BadParameter(f"unknown embedding profile: {profile_id}")
    return EmbeddingProfile(provider=str(row[0]), model=str(row[1]), dim=int(row[2]))


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``index`` command group on the root app."""
    index_app = typer.Typer(help="Embedding coverage and vector index maintenance.")
    app.add_typer(index_app, name="index")

    @index_app.command("embed")
    def embed(ctx: typer.Context) -> None:
        """Embed and store every chunk missing a vector for the active profile."""
        try:
            with container(ctx) as instance:
                count = instance.retrieval.ensure_embeddings()
                profile = instance.embeddings.profile
        except ClinicRagError as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(1) from exc
        typer.echo(f"embedded {count} chunks for {profile.id}")

    @index_app.command("rebuild")
    def rebuild(
        ctx: typer.Context,
        profile: Annotated[
            str | None,
            typer.Option("--profile", help="Embedding profile id to rebuild."),
        ] = None,
    ) -> None:
        """Rebuild the derived vector table from stored embeddings."""
        try:
            with container(ctx) as instance:
                target = (
                    instance.embeddings.profile
                    if profile is None
                    else _load_profile(instance, profile, instance.embeddings)
                )
                count = instance.vector.rebuild(target)
        except (ClinicRagError, typer.BadParameter) as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(2) from exc
        typer.echo(f"rebuilt {count} vectors for {target.id}")

    @index_app.command("status")
    def status(
        ctx: typer.Context,
        json_output: Annotated[
            bool, typer.Option("--json", help="Print a single JSON document.")
        ] = False,
    ) -> None:
        """Print chunk, embedding and vector backend status."""
        with container(ctx) as instance:
            profile = instance.embeddings.profile
            missing = len(instance.document_store.missing_embeddings(profile))
            with instance.engine.connect() as conn:
                chunks = int(conn.exec_driver_sql("SELECT count(*) FROM chunks").scalar_one())
                embedded = int(
                    conn.exec_driver_sql(
                        "SELECT count(*) FROM chunk_embeddings WHERE profile_id = ?",
                        (profile.id,),
                    ).scalar_one()
                )
            payload = {
                "chunks": chunks,
                "embedded": embedded,
                "missing": missing,
                "backend": instance.vector.backend,
                "profile": profile.id,
            }
        if json_output:
            typer.echo(json.dumps(payload))
            return
        table = Table(
            Column("Chunks", no_wrap=True, justify="right"),
            Column("Embedded", no_wrap=True, justify="right"),
            Column("Missing", no_wrap=True, justify="right"),
            Column("Backend", no_wrap=True),
            Column("Profile", no_wrap=True),
        )
        table.add_row(
            str(payload["chunks"]),
            str(payload["embedded"]),
            str(payload["missing"]),
            str(payload["backend"]),
            str(payload["profile"]),
        )
        console.print(table, crop=False)
