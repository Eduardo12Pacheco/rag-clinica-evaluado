"""Generated docs do not drift from the settings model or compiled graph (T11)."""

from __future__ import annotations

from pathlib import Path

from clinic_rag.adapters.cli.commands.config import render_configuration_docs
from clinic_rag.adapters.cli.commands.graph import render_graph_docs
from clinic_rag.application.graph.builder import draw_mermaid
from clinic_rag.bootstrap import build_container
from clinic_rag.config import Settings

ROOT = Path(__file__).resolve().parents[2]


def test_configuration_doc_is_generated_from_settings() -> None:
    committed = (ROOT / "docs" / "CONFIGURATION.md").read_text(encoding="utf-8")

    assert committed == render_configuration_docs()


def test_graph_doc_is_generated_from_the_compiled_graph(tmp_path: Path) -> None:
    container = build_container(Settings(home=tmp_path, fake=True))
    try:
        rendered = render_graph_docs(draw_mermaid(container.graph_deps))
    finally:
        container.close()
    committed = (ROOT / "docs" / "graph.md").read_text(encoding="utf-8")

    assert committed == rendered
    assert "retrieve_one" in committed
