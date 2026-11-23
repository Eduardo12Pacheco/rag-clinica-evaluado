"""``clinic-rag search``: retrieval only, with score breakdown (D32, T8)."""

from __future__ import annotations

import json
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Column, Table

from clinic_rag.adapters.cli.commands._shared import ContainerFactory
from clinic_rag.domain.errors import ClinicRagError
from clinic_rag.domain.models import RetrievalMode, Role

console = Console(width=200)


def _score(value: float | None) -> str:
    return "-" if value is None else f"{value:.4f}"


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``search`` command on the root app."""

    @app.command("search")
    def search(  # noqa: PLR0913, PLR0917
        ctx: typer.Context,
        query: Annotated[str, typer.Argument(help="Question or keywords to search for.")],
        role: Annotated[
            str, typer.Option("--role", help="Retrieval role: patient or operator.")
        ] = "patient",
        k: Annotated[int, typer.Option("--k", help="Number of results (1-20).")] = 5,
        mode: Annotated[
            str, typer.Option("--mode", help="Retrieval mode: bm25, vector or hybrid.")
        ] = "hybrid",
        rerank: Annotated[
            bool, typer.Option("--rerank/--no-rerank", help="Apply the configured reranker.")
        ] = False,
        json_output: Annotated[
            bool, typer.Option("--json", help="Print a single JSON document.")
        ] = False,
    ) -> None:
        """Search the local index and print rank and score breakdown."""
        try:
            retrieval_role = Role(role)
            retrieval_mode = RetrievalMode(mode)
        except ValueError as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(2) from exc
        try:
            with container(ctx) as instance:
                result = instance.retrieval.search(
                    query,
                    role=retrieval_role,
                    k=k,
                    mode=retrieval_mode,
                    rerank=rerank,
                )
        except ClinicRagError as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(1) from exc
        if json_output:
            payload = result.model_dump(mode="json")
            payload["total"] = len(result.items)
            typer.echo(json.dumps(payload, ensure_ascii=False))
            return
        if not result.items:
            typer.echo("no results")
            return
        table = Table(
            Column("Rank", no_wrap=True),
            Column("Document", no_wrap=True),
            Column("Chunk", no_wrap=True),
            Column("Class", no_wrap=True),
            Column("BM25", no_wrap=True, justify="right"),
            Column("Vector", no_wrap=True, justify="right"),
            Column("RRF", no_wrap=True, justify="right"),
            Column("Rerank", no_wrap=True, justify="right"),
            Column("Snippet", no_wrap=True),
        )
        for item in result.items:
            table.add_row(
                str(item.rank),
                item.doc_id,
                item.chunk_id,
                item.classification.value,
                _score(item.scores.bm25_score),
                _score(item.scores.vector_distance),
                _score(item.scores.rrf),
                _score(item.scores.rerank),
                item.text.replace("\n", " ")[:80],
            )
        console.print(table, crop=False)
        typer.echo(f"{len(result.items)} results in {result.latency_ms:.1f} ms")
