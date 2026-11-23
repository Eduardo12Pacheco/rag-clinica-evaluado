"""Unit tests for the three chunking strategies (D8, S10)."""

from __future__ import annotations

from itertools import pairwise

import pytest

from clinic_rag.domain.chunking import (
    ChunkerConfig,
    FixedSizeChunker,
    MarkdownHeaderChunker,
    RecursiveChunker,
    heading_path_at,
    index_text_for,
    make_chunker,
)
from clinic_rag.domain.models import ChunkDraft, Heading, ParsedDocument

CONFIG_IDS = ["fixed_400_80", "recursive_400_80", "markdown_600", "markdown_300"]


def _doc(text: str, *, title: str = "Documento de prueba", headings: list[Heading] | None = None):
    return ParsedDocument(title=title, text=text, headings=headings or [])


def _assert_spans(canonical: str, chunks: list[ChunkDraft]) -> None:
    for chunk in chunks:
        assert canonical[chunk.start : chunk.end] == chunk.text
        assert chunk.text
        assert chunk.text == chunk.text.strip()


def _assert_covered(canonical: str, chunks: list[ChunkDraft]) -> None:
    covered = [False] * len(canonical)
    for chunk in chunks:
        for index in range(chunk.start, chunk.end):
            covered[index] = True
    for index, char in enumerate(canonical):
        if not char.isspace():
            assert covered[index], f"character {index} ({char!r}) is not covered"


def test_config_ids_and_factory() -> None:
    fixed = make_chunker("fixed_400_80")
    assert isinstance(fixed, FixedSizeChunker)
    assert fixed.config == ChunkerConfig(
        strategy="fixed", size=400, overlap=80, min_size=0, context_header=True
    )
    recursive = make_chunker("recursive_400_80")
    assert isinstance(recursive, RecursiveChunker)
    markdown = make_chunker("markdown_600")
    assert isinstance(markdown, MarkdownHeaderChunker)
    assert markdown.config.min_size == 150
    assert markdown.config.overlap == 0
    assert make_chunker("markdown_300").config.min_size == 75
    assert fixed.config_id == "fixed_400_80"
    assert markdown.config_id == "markdown_600"


@pytest.mark.parametrize(
    "config_id",
    ["fixed_400_80", "recursive_400_80", "markdown_600", "markdown_300"],
)
def test_empty_and_whitespace_only_text_produce_no_chunks(config_id: str) -> None:
    chunker = make_chunker(config_id)
    assert chunker.chunk(_doc("")) == []
    assert chunker.chunk(_doc("   \n\n\t  ")) == []


@pytest.mark.parametrize("config_id", CONFIG_IDS)
def test_text_shorter_than_size_is_one_stripped_chunk(config_id: str) -> None:
    chunker = make_chunker(config_id)
    text = "  La limpieza dental cuesta $40.00 y dura 45 minutos.  "
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) == 1
    assert chunks[0].text == text.strip()
    _assert_spans(text, chunks)


@pytest.mark.parametrize("config_id", CONFIG_IDS)
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_boundary_sizes(config_id: str, delta: int) -> None:
    chunker = make_chunker(config_id)
    size = chunker.config.size
    text = ("palabra " * (size // 8 + 2))[: size + delta].strip()
    chunks = chunker.chunk(_doc(text))
    assert chunks
    _assert_spans(text, chunks)
    _assert_covered(text, chunks)


@pytest.mark.parametrize("config_id", CONFIG_IDS)
def test_one_giant_token_is_hard_split(config_id: str) -> None:
    chunker = make_chunker(config_id)
    text = "x" * 5000
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) >= 2
    _assert_spans(text, chunks)
    _assert_covered(text, chunks)
    assert all(len(chunk.text) <= chunker.config.size for chunk in chunks)


def test_fixed_chunker_moves_break_to_whitespace_and_keeps_overlap() -> None:
    chunker = make_chunker("fixed_400_80")
    text = ("palabra " * 200).strip()
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) > 1
    _assert_spans(text, chunks)
    _assert_covered(text, chunks)
    for previous, current in pairwise(chunks):
        overlap = previous.end - current.start
        assert 0 <= max(0, overlap) <= chunker.config.overlap


def test_recursive_chunker_respects_size_and_overlap() -> None:
    chunker = make_chunker("recursive_400_80")
    text = "Oración corta. " * 120
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) > 1
    _assert_spans(text, chunks)
    _assert_covered(text, chunks)
    assert all(len(chunk.text) <= chunker.config.size for chunk in chunks)
    for previous, current in pairwise(chunks):
        assert 0 <= max(0, previous.end - current.start) <= chunker.config.overlap


def test_markdown_only_headings_produces_one_chunk_per_section() -> None:
    chunker = make_chunker("markdown_600")
    text = "# Título\n\n## Sección A\n\n### Detalle\n"
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) == 3
    assert [chunk.heading_path for chunk in chunks] == [
        ("Título",),
        ("Título", "Sección A"),
        ("Título", "Sección A", "Detalle"),
    ]
    _assert_spans(text, chunks)


def test_markdown_splits_sections_and_tracks_heading_path() -> None:
    chunker = make_chunker("markdown_300")
    body = "contenido " * 20
    text = (
        f"# Clínica\n\n## Horarios\n\n{body}\n\n## Servicios\n\n{body}\n\n### Detalle\n\n{body}\n"
    )
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) >= 3
    _assert_spans(text, chunks)
    _assert_covered(text, chunks)
    paths = [chunk.heading_path for chunk in chunks]
    assert ("Clínica", "Horarios") in paths
    assert ("Clínica", "Servicios") in paths
    assert ("Clínica", "Servicios", "Detalle") in paths
    assert all(len(chunk.text) <= chunker.config.size for chunk in chunks)


def test_markdown_heading_inside_fenced_code_is_not_a_section() -> None:
    chunker = make_chunker("markdown_600")
    text = "# Título\n\n```python\n# no es una sección\nprint('hola')\n```\n"
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) == 1
    assert chunks[0].heading_path == ("Título",)
    assert "no es una sección" in chunks[0].text


def test_markdown_small_siblings_with_same_parent_merge() -> None:
    chunker = make_chunker("markdown_600")
    text = "## A\n\nTexto A.\n\n## B\n\nTexto B.\n"
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) == 1
    assert chunks[0].heading_path == ("A",)
    assert "Texto A." in chunks[0].text
    assert "Texto B." in chunks[0].text


def test_markdown_siblings_under_different_parents_do_not_merge() -> None:
    chunker = make_chunker("markdown_600")
    text = "# Uno\n\n## A\n\nTexto A.\n\n# Dos\n\n## B\n\nTexto B.\n"
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) == 4
    assert [chunk.heading_path for chunk in chunks] == [
        ("Uno",),
        ("Uno", "A"),
        ("Dos",),
        ("Dos", "B"),
    ]
    assert not any("Texto A." in chunk.text and "Texto B." in chunk.text for chunk in chunks)


def test_markdown_without_headings_falls_back_to_recursive() -> None:
    chunker = make_chunker("markdown_300")
    text = "Oración simple. " * 100
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) > 1
    assert all(chunk.heading_path == () for chunk in chunks)
    _assert_spans(text, chunks)
    _assert_covered(text, chunks)


def test_spanish_accents_and_emoji_are_preserved() -> None:
    chunker = make_chunker("fixed_400_80")
    text = "Odontopediatría: niños y niñas 🦷 con cariño. Cambio de muela."
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) == 1
    assert chunks[0].text == text


def test_consecutive_blank_lines_do_not_create_empty_chunks() -> None:
    chunker = make_chunker("recursive_400_80")
    text = "Primer bloque.\n\n\n\nSegundo bloque.\n\n\nTercer bloque."
    chunks = chunker.chunk(_doc(text))
    assert all(chunk.text for chunk in chunks)
    _assert_spans(text, chunks)


def test_index_text_for_includes_title_and_heading_path() -> None:
    assert (
        index_text_for("Horarios", ("Clínica", "Atención"), "Abrimos a las 08:00.")
        == "Horarios › Clínica › Atención\nAbrimos a las 08:00."  # noqa: RUF001 - D8 separator
    )
    assert index_text_for("Horarios", (), "Abrimos a las 08:00.") == (
        "Horarios\nAbrimos a las 08:00."
    )
    assert index_text_for("Horarios", ("Clínica",), "Abrimos.", context_header=False) == "Abrimos."


def test_invalid_configs_are_rejected() -> None:
    with pytest.raises(ValueError, match="unknown chunker"):
        make_chunker("bogus_400")
    with pytest.raises(ValueError, match="chunk size"):
        ChunkerConfig(strategy="fixed", size=40, overlap=0)
    with pytest.raises(ValueError, match="overlap"):
        ChunkerConfig(strategy="fixed", size=400, overlap=400)


def test_non_markdown_config_without_overlap_and_heading_path_helper() -> None:
    assert make_chunker("fixed_400").config_id == "fixed_400"
    headings = [
        Heading(level=1, text="Clínica", start=0, end=10),
        Heading(level=2, text="Horarios", start=20, end=30),
        Heading(level=2, text="Servicios", start=40, end=50),
    ]
    assert heading_path_at(headings, 5) == ("Clínica",)
    assert heading_path_at(headings, 25) == ("Clínica", "Horarios")
    assert heading_path_at(headings, 45) == ("Clínica", "Servicios")


def test_config_validation_covers_every_guard() -> None:
    with pytest.raises(ValueError, match="unknown chunking strategy"):
        ChunkerConfig(strategy="bogus", size=400)
    with pytest.raises(ValueError, match="min_size"):
        ChunkerConfig(strategy="fixed", size=400, min_size=-1)
    with pytest.raises(ValueError, match="unknown chunker"):
        make_chunker("markdown_600_80")


def test_recursive_chunker_adds_whole_piece_overlap() -> None:
    chunker = make_chunker("recursive_400_80")
    text = ("x" * 56 + "\n\n") * 11
    chunks = chunker.chunk(_doc(text))
    assert len(chunks) > 1
    _assert_spans(text, chunks)
    assert any(previous.end > current.start for previous, current in pairwise(chunks))


def test_markdown_preamble_and_unclosed_fence_are_safe() -> None:
    chunker = make_chunker("markdown_600")
    text = "\n\n# Título\n\n~~~\n# no heading\n~~~\n\n## Sección\n\nContenido.\n"
    chunks = chunker.chunk(_doc(text))
    _assert_spans(text, chunks)
    _assert_covered(text, chunks)
    assert chunks[0].heading_path == ("Título",)
    assert all("no heading" not in chunk.heading_path for chunk in chunks)
