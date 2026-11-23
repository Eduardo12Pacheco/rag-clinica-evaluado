"""``clinic-rag models``: reranker download and status (D18, S15)."""

from __future__ import annotations

import json
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Column, Table

from clinic_rag.adapters.cli.commands._shared import ContainerFactory
from clinic_rag.adapters.rerank.model_store import HfModelStore
from clinic_rag.domain.errors import ChecksumMismatch, ClinicRagError

console = Console(width=200)


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``models`` command group on the root app."""
    models_app = typer.Typer(help="Downloadable model files (ONNX reranker).")
    app.add_typer(models_app, name="models")

    @models_app.command("pull")
    def pull(
        ctx: typer.Context,
        target: Annotated[
            str, typer.Argument(help="Model to download; only 'reranker' is supported.")
        ] = "reranker",
    ) -> None:
        """Download the pinned reranker files and verify their SHA-256."""
        if target != "reranker":
            typer.echo(f"error: unsupported model {target!r}", err=True)
            raise typer.Exit(2)
        with container(ctx) as instance:
            store = HfModelStore(
                instance.settings.data_dir, variant=instance.settings.rerank_onnx_variant
            )
        last_percent = -1

        def progress(done: int, total: int) -> None:
            nonlocal last_percent
            percent = 100 if total <= 0 else int(done * 100 / total)
            if percent != last_percent:
                last_percent = percent
                typer.echo(f"downloading {percent}% ({done}/{total} bytes)", err=True)

        try:
            files = store.pull(progress)
        except (ChecksumMismatch, ClinicRagError) as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(1) from exc
        typer.echo(f"tokenizer: {files.tokenizer}")
        typer.echo(f"model: {files.model}")

    @models_app.command("status")
    def status(
        ctx: typer.Context,
        json_output: Annotated[
            bool, typer.Option("--json", help="Print a single JSON document.")
        ] = False,
    ) -> None:
        """Print whether the reranker files are present and verified."""
        with container(ctx) as instance:
            store = HfModelStore(
                instance.settings.data_dir, variant=instance.settings.rerank_onnx_variant
            )
            model_status = store.status()
            files = store.paths()
        payload = {
            "downloaded": model_status.downloaded,
            "available": model_status.available,
            "bytes": model_status.bytes,
            "variant": model_status.variant,
            "tokenizer": str(files.tokenizer),
            "model": str(files.model),
        }
        if json_output:
            typer.echo(json.dumps(payload))
            return
        table = Table(
            Column("Downloaded", no_wrap=True),
            Column("Variant", no_wrap=True),
            Column("Bytes", no_wrap=True, justify="right"),
            Column("Model", no_wrap=True),
        )
        table.add_row(
            "yes" if model_status.downloaded else "no",
            model_status.variant,
            str(model_status.bytes),
            str(files.model),
        )
        console.print(table, crop=False)
