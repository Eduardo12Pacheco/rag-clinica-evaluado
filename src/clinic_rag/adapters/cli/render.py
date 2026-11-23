"""Rich renderers shared by ``ask`` and ``chat`` (D32)."""

from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Column, Table

from clinic_rag.application.ports import TraceRecord
from clinic_rag.domain.models import Answer

console = Console(width=200)


def _status_style(answer: Answer) -> str:
    if answer.status.value == "answered":
        return "green"
    if answer.status.value.startswith("blocked"):
        return "red"
    return "yellow"


def answer_panel(answer: Answer) -> Panel:
    """Build the answer panel with status, latency and groundedness."""
    grounded = ""
    if answer.groundedness is not None:
        grounded = (
            f"\n[dim]Verificación: {answer.groundedness.supported}/"
            f"{answer.groundedness.total} oraciones respaldadas · "
            f"{answer.groundedness.judge}[/dim]"
        )
    body = (
        f"{answer.text}\n\n"
        f"[dim]{answer.status.value} · {answer.latency_ms:.0f} ms · "
        f"{answer.usage.total} tokens[/dim]{grounded}"
    )
    style = _status_style(answer)
    return Panel(body, title=f"[{style}]Respuesta[/]", border_style=style)


def print_citations(answer: Answer) -> None:
    """Print the sources table for an answer."""
    if not answer.citations:
        return
    table = Table(
        Column("#", no_wrap=True, justify="right"),
        Column("Document", no_wrap=True),
        Column("Section", no_wrap=True),
        Column("Chunk", no_wrap=True),
    )
    for citation in answer.citations:
        table.add_row(
            str(citation.n),
            citation.doc_id,
            " > ".join(citation.heading_path) or "-",
            citation.chunk_id,
        )
    console.print(table, crop=False)


def print_trace(trace: TraceRecord | None) -> None:
    """Print the compact node timeline of a stored trace."""
    if trace is None:
        console.print("[yellow]No trace stored for this run.[/yellow]")
        return
    nodes: list[dict[str, Any]] = list(trace.data.get("nodes") or [])
    if not nodes:
        console.print("[yellow]The trace has no node timeline.[/yellow]")
        return
    table = Table(
        Column("Node", no_wrap=True),
        Column("Duration (ms)", no_wrap=True, justify="right"),
        Column("Summary", no_wrap=True),
    )
    for node in nodes:
        table.add_row(
            str(node.get("node", "?")),
            f"{float(node.get('duration_ms', 0.0)):.2f}",
            str(node.get("summary", ""))[:160],
        )
    console.print(table, crop=False)


def render_answer(
    answer: Answer, *, trace: TraceRecord | None = None, show_trace: bool = False
) -> None:
    """Render one answer, its citations and (optionally) its trace."""
    console.print(answer_panel(answer))
    if answer.guard.action.value != "pass":
        console.print(f"[yellow]Guard: {answer.guard.action.value} ({answer.guard.rule})[/yellow]")
    if answer.sub_queries:
        console.print("[dim]Sub-consultas: " + " · ".join(answer.sub_queries) + "[/dim]")
    print_citations(answer)
    if show_trace:
        print_trace(trace)


__all__ = ["answer_panel", "console", "print_citations", "print_trace", "render_answer"]
