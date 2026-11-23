"""Typer command line interface for ``clinic-rag``."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.table import Column, Table

from clinic_rag import __version__
from clinic_rag.adapters.cli.commands._shared import current_settings, merge_reports
from clinic_rag.adapters.cli.commands.api import register as register_api
from clinic_rag.adapters.cli.commands.ask import register as register_ask
from clinic_rag.adapters.cli.commands.audit import register as register_audit
from clinic_rag.adapters.cli.commands.chat import register as register_chat
from clinic_rag.adapters.cli.commands.config import register as register_config
from clinic_rag.adapters.cli.commands.doctor import register as register_doctor
from clinic_rag.adapters.cli.commands.eval import register as register_eval
from clinic_rag.adapters.cli.commands.experiment import register as register_experiment
from clinic_rag.adapters.cli.commands.graph import register as register_graph
from clinic_rag.adapters.cli.commands.index import register as register_index
from clinic_rag.adapters.cli.commands.mcp import mcp_app
from clinic_rag.adapters.cli.commands.models import register as register_models
from clinic_rag.adapters.cli.commands.search import register as register_search
from clinic_rag.adapters.cli.commands.seed import register as register_seed
from clinic_rag.adapters.cli.commands.serve import register as register_serve
from clinic_rag.adapters.cli.commands.ui import register as register_ui
from clinic_rag.adapters.cli.commands.users import register as register_users
from clinic_rag.application.ports import DocumentFilters
from clinic_rag.bootstrap import Container, build_container
from clinic_rag.config import Settings
from clinic_rag.domain.errors import ClinicRagError
from clinic_rag.domain.models import DocumentSummary, IngestReport, Role
from clinic_rag.logging import configure_logging

app = typer.Typer(
    name="clinic-rag",
    help="Measured, access-controlled RAG assistant for Clínica Dental Ceibo.",
    no_args_is_help=True,
    add_completion=False,
)
docs_app = typer.Typer(help="List, inspect, delete and release ingested documents.")
app.add_typer(docs_app, name="docs")
app.add_typer(mcp_app, name="mcp")

console = Console(width=200)


@app.callback()
def main(
    ctx: typer.Context,
    fake: Annotated[
        bool,
        typer.Option(
            "--fake",
            help="Force deterministic fake chat, embedding, judge and reranker models.",
        ),
    ] = False,
    home: Annotated[
        Path | None,
        typer.Option(
            "--home",
            envvar="CLINIC_HOME",
            help="Data directory for the local database, models and runs.",
        ),
    ] = None,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Enable verbose logging."),
    ] = False,
) -> None:
    """Global options shared by every command."""
    overrides: dict[str, Any] = {}
    if home is not None:
        overrides["home"] = home
    if fake:
        overrides["fake"] = True
    if verbose:
        overrides["log_level"] = "DEBUG"
    settings = Settings(**overrides)
    configure_logging(settings)
    ctx.obj = {"settings": settings}


def _settings(ctx: typer.Context) -> Settings:
    return current_settings(ctx)


@contextmanager
def _container(ctx: typer.Context) -> Iterator[Container]:
    instance = build_container(_settings(ctx))
    try:
        yield instance
    finally:
        instance.close()


def _merge_report(total: IngestReport, report: IngestReport) -> IngestReport:
    return merge_reports(total, report)


def _report_payload(report: IngestReport) -> dict[str, Any]:
    return {
        "added": report.added,
        "updated": report.updated,
        "unchanged": report.unchanged,
        "deleted": report.deleted,
        "quarantined": report.quarantined,
        "failed": report.failed,
        "warnings": report.warnings,
    }


@app.command()
def version(
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print a single JSON document."),
    ] = False,
) -> None:
    """Print the installed version."""
    if json_output:
        typer.echo(json.dumps({"version": __version__}))
    else:
        typer.echo(__version__)


@app.command()
def ingest(  # noqa: PLR0913, PLR0917
    ctx: typer.Context,
    paths: Annotated[list[Path], typer.Argument(help="Files or directories to ingest.")],
    classification: Annotated[
        str | None,
        typer.Option("--classification", help="Force public or internal for every file."),
    ] = None,
    doc_id: Annotated[
        str | None,
        typer.Option("--doc-id", help="Force the document id (single-file ingestion)."),
    ] = None,
    allow_flagged: Annotated[
        bool,
        typer.Option(
            "--allow-flagged",
            help="Index injection-flagged documents instead of quarantining.",
        ),
    ] = False,
    json_output: Annotated[
        bool,
        typer.Option("--json", help="Print a single JSON document."),
    ] = False,
) -> None:
    """Ingest Markdown, PDF, HTML or DOCX files into the local index."""
    total = IngestReport()
    try:
        with _container(ctx) as container:
            for path in paths:
                total = _merge_report(
                    total,
                    container.ingest.ingest_path(
                        path,
                        classification=classification,
                        doc_id=doc_id,
                        allow_flagged=allow_flagged,
                    ),
                )
    except ClinicRagError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    if json_output:
        typer.echo(json.dumps(_report_payload(total)))
    else:
        typer.echo(
            f"added {total.added} · updated {total.updated} · unchanged {total.unchanged} · "
            f"quarantined {total.quarantined} · failed {total.failed}"
        )
        for warning in total.warnings:
            typer.echo(f"warning: {warning}", err=True)
    raise typer.Exit(1 if total.failed else 0)


def _document_rows(documents: list[DocumentSummary]) -> list[dict[str, Any]]:
    return [
        {
            "id": document.id,
            "title": document.title,
            "classification": document.classification.value,
            "status": document.status,
            "version": document.version,
            "chunks": document.n_chunks,
            "updated": document.updated_at,
        }
        for document in documents
    ]


@docs_app.command("list")
def docs_list(
    ctx: typer.Context,
    role: Annotated[str, typer.Option("--role", help="patient or operator.")] = "operator",
    classification: Annotated[
        str | None, typer.Option("--classification", help="public or internal.")
    ] = None,
    status: Annotated[
        str | None, typer.Option("--status", help="active, quarantined or deleted.")
    ] = None,
    json_output: Annotated[
        bool, typer.Option("--json", help="Print a single JSON document.")
    ] = False,
) -> None:
    """List documents visible to a role."""
    try:
        retrieval_role = Role(role)
    except ValueError as exc:
        typer.echo(f"error: invalid role {role!r}", err=True)
        raise typer.Exit(2) from exc
    filters = {"role": retrieval_role, "status": status, "classification": classification}
    try:
        with _container(ctx) as container:
            documents = container.document_store.list_documents(
                DocumentFilters.model_validate(filters)
            )
    except (ClinicRagError, ValueError) as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(2) from exc
    if json_output:
        typer.echo(json.dumps({"items": _document_rows(documents), "total": len(documents)}))
        return
    table = Table(
        Column("ID", no_wrap=True),
        Column("Title", no_wrap=True),
        Column("Classification", no_wrap=True),
        Column("Status", no_wrap=True),
        Column("Version", no_wrap=True),
        Column("Chunks", no_wrap=True),
    )
    for document in documents:
        table.add_row(
            document.id,
            document.title,
            document.classification.value,
            document.status,
            str(document.version),
            str(document.n_chunks),
        )
    console.print(table, crop=False)
    typer.echo(f"documents: {len(documents)}")


@docs_app.command("show")
def docs_show(ctx: typer.Context, doc_id: str) -> None:
    """Show one document and its current chunks."""
    try:
        with _container(ctx) as container:
            document = container.document_store.get_document(doc_id)
            if document is None:
                typer.echo(f"error: document {doc_id!r} does not exist", err=True)
                raise typer.Exit(1)
            chunks = container.document_store.list_chunks(doc_id)
    except ClinicRagError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(
        f"{document.id}: {document.title}\n"
        f"classification: {document.classification.value}\n"
        f"status: {document.status}\n"
        f"version: {document.current_version}\n"
        f"chunks: {len(chunks)}"
    )
    if chunks:
        table = Table(
            Column("Ordinal", no_wrap=True),
            Column("Heading", no_wrap=True),
            Column("Characters", no_wrap=True),
            Column("Risk", no_wrap=True),
        )
        for chunk in chunks:
            table.add_row(
                str(chunk.ordinal),
                " > ".join(chunk.heading_path),
                str(len(chunk.text)),
                ",".join(chunk.risk_flags) or "-",
            )
        console.print(table, crop=False)


@docs_app.command("versions")
def docs_versions(ctx: typer.Context, doc_id: str) -> None:
    """Show the version history of a document."""
    try:
        with _container(ctx) as container:
            versions = container.document_store.list_versions(doc_id)
    except ClinicRagError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    if not versions:
        typer.echo(f"error: document {doc_id!r} has no versions", err=True)
        raise typer.Exit(1)
    table = Table(
        Column("Version", no_wrap=True),
        Column("Hash", no_wrap=True),
        Column("Title", no_wrap=True),
        Column("Created", no_wrap=True),
        Column("Current", no_wrap=True),
    )
    for item in versions:
        table.add_row(
            f"v{item.version}",
            item.content_hash[:12],
            item.title,
            item.created_at,
            "yes" if item.is_current else "",
        )
    console.print(table, crop=False)


@docs_app.command("delete")
def docs_delete(
    ctx: typer.Context,
    doc_id: str,
    yes: Annotated[
        bool, typer.Option("--yes", "-y", help="Do not prompt for confirmation.")
    ] = False,
) -> None:
    """Delete a document's chunks and indexes, keeping its version history."""
    if not yes and not typer.confirm(f"Delete {doc_id}? Version history is kept."):
        raise typer.Exit(1)
    try:
        with _container(ctx) as container:
            deleted = container.ingest.delete(doc_id)
    except ClinicRagError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    if not deleted:
        typer.echo(f"error: document {doc_id!r} does not exist", err=True)
        raise typer.Exit(1)
    typer.echo(f"deleted {doc_id}")


@docs_app.command("release")
def docs_release(ctx: typer.Context, doc_id: str) -> None:
    """Release a quarantined document into the active index."""
    try:
        with _container(ctx) as container:
            outcome = container.ingest.release(doc_id)
    except ClinicRagError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"{outcome.action} {outcome.doc_id} v{outcome.version} ({outcome.n_chunks} chunks)")


register_search(app, container=_container)
register_index(app, container=_container)
register_models(app, container=_container)
register_seed(app, container=_container)
register_ask(app, container=_container)
register_chat(app, container=_container)
register_graph(app, container=_container)
register_audit(app, container=_container)
register_doctor(app, container=_container)
register_config(app, container=_container)
register_users(app, container=_container)
register_serve(app)
register_ui(app)
register_api(app)
register_eval(app)
register_experiment(app)
