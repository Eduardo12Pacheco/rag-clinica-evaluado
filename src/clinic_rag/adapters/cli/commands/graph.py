"""``clinic-rag graph``: Mermaid export and committed-graph drift check (S31, T11)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from clinic_rag.adapters.cli.commands._shared import ContainerFactory
from clinic_rag.application.graph.builder import draw_mermaid

DEFAULT_GRAPH_PATH = Path("docs/graph.md")


def render_graph_docs(mermaid: str) -> str:
    """Wrap the compiled graph's Mermaid in the committed documentation file."""
    diagram = mermaid.strip()
    return (
        "# Grafo del agente\n"
        "\n"
        "Generado por `clinic-rag graph --mermaid --write docs/graph.md`. No lo edite a mano:\n"
        "el test de deriva falla si el grafo compilado y este documento difieren.\n"
        "\n"
        "```mermaid\n"
        f"{diagram}\n"
        "```\n"
    )


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``graph`` command on the root app."""

    @app.command("graph")
    def graph(
        ctx: typer.Context,
        mermaid: Annotated[
            bool, typer.Option("--mermaid", help="Print the raw Mermaid diagram.")
        ] = False,
        write: Annotated[
            Path | None,
            typer.Option("--write", help="Write the documentation file to this path."),
        ] = None,
        check: Annotated[
            bool,
            typer.Option("--check", help="Fail when docs/graph.md drifts from the compiled graph."),
        ] = False,
    ) -> None:
        """Print, write or verify the Mermaid rendering of the compiled graph."""
        with container(ctx) as instance:
            diagram = draw_mermaid(instance.graph_deps)
        rendered = render_graph_docs(diagram)
        if write is not None:
            write.parent.mkdir(parents=True, exist_ok=True)
            write.write_text(rendered, encoding="utf-8")
            typer.echo(f"wrote {write}")
        if mermaid:
            typer.echo(diagram)
        if check:
            current = (
                DEFAULT_GRAPH_PATH.read_text(encoding="utf-8")
                if DEFAULT_GRAPH_PATH.exists()
                else ""
            )
            if current != rendered:
                typer.echo(
                    f"error: {DEFAULT_GRAPH_PATH} is out of date; run "
                    "clinic-rag graph --mermaid --write docs/graph.md",
                    err=True,
                )
                raise typer.Exit(4)
            typer.echo(f"{DEFAULT_GRAPH_PATH}: up to date")
        if not mermaid and write is None and not check:
            typer.echo("nothing to do: pass --mermaid, --write or --check", err=True)
            raise typer.Exit(2)


__all__ = ["register", "render_graph_docs"]
