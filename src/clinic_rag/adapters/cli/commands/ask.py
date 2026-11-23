"""``clinic-rag ask``: one-shot agentic answer with citations (S43, T11)."""

from __future__ import annotations

import json
from typing import Annotated, Any

import typer
from rich.console import Console

from clinic_rag.adapters.cli.commands._shared import (
    ContainerFactory,
    container_for,
    current_settings,
)
from clinic_rag.adapters.cli.render import render_answer
from clinic_rag.domain.errors import ClinicRagError, NotSeeded
from clinic_rag.domain.models import JudgeKind, RetrievalMode, Role, RunOptions

console = Console(width=200)

MODEL_OVERRIDES: dict[str, dict[str, Any]] = {
    "fake": {"fake": True},
    "ollama": {"fake": False, "chat_provider": "ollama", "embedding_provider": "ollama"},
    "openai": {"fake": False, "chat_provider": "openai"},
}


def register(app: typer.Typer, *, container: ContainerFactory) -> None:
    """Register the ``ask`` command on the root app."""

    @app.command("ask")
    def ask(  # noqa: PLR0913, PLR0917
        ctx: typer.Context,
        question: Annotated[str, typer.Argument(help="Question to ask the assistant.")],
        role: Annotated[
            str, typer.Option("--role", help="Retrieval role: patient or operator.")
        ] = "patient",
        k: Annotated[int, typer.Option("--k", help="Chunks retrieved per sub-query (1-20).")] = 5,
        mode: Annotated[
            str, typer.Option("--mode", help="Retrieval mode: bm25, vector or hybrid.")
        ] = "hybrid",
        rerank: Annotated[
            bool, typer.Option("--rerank/--no-rerank", help="Apply the configured reranker.")
        ] = False,
        judge: Annotated[
            str, typer.Option("--judge", help="Groundedness judge: off, deterministic or llm.")
        ] = "deterministic",
        model: Annotated[
            str, typer.Option("--model", help="Model profile: fake, ollama or openai.")
        ] = "auto",
        json_output: Annotated[
            bool, typer.Option("--json", help="Print a single JSON document.")
        ] = False,
        trace: Annotated[
            bool, typer.Option("--trace", help="Print the node timeline of the run.")
        ] = False,
    ) -> None:
        """Ask one question and print the answer, citations, guard and timings."""
        try:
            retrieval_role = Role(role)
            retrieval_mode = RetrievalMode(mode)
            judge_kind = JudgeKind(judge)
            overrides = {} if model == "auto" else MODEL_OVERRIDES[model]
            settings = current_settings(ctx).model_copy(update=overrides)
        except (ValueError, KeyError) as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(2) from exc
        options = RunOptions(
            k=k,
            mode=retrieval_mode,
            rerank=rerank,
            judge=judge_kind,
        )
        try:
            with container_for(settings) as instance:
                if instance.document_store.count_documents() == 0:
                    raise NotSeeded(
                        "No documents are indexed in this data directory. Ejecute clinic-rag seed."
                    )
                answer = instance.runner.run(
                    question,
                    role=retrieval_role,
                    options=options,
                    channel="cli",
                )
                stored_trace = instance.traces.get(answer.trace_id) if trace else None
        except NotSeeded as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(3) from exc
        except ClinicRagError as exc:
            typer.echo(f"error: {exc}", err=True)
            raise typer.Exit(1) from exc
        if json_output:
            typer.echo(json.dumps(answer.to_public_dict(), ensure_ascii=False))
            return
        render_answer(answer, trace=stored_trace, show_trace=trace)


__all__ = ["register"]
