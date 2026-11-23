"""Typer command line interface for ``clinic-rag``."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from clinic_rag import __version__

app = typer.Typer(
    name="clinic-rag",
    help="Measured, access-controlled RAG assistant for Clínica Dental Ceibo.",
    no_args_is_help=True,
    add_completion=False,
)


@app.callback()
def main(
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
    """Global options shared by every command.

    They are parsed here and applied to the composition root by the facade task.
    """
    del fake, home, verbose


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
