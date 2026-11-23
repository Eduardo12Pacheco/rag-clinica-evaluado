"""Property tests for chunking invariants (S10)."""

from __future__ import annotations

from itertools import pairwise

from hypothesis import given, settings
from hypothesis import strategies as st

from clinic_rag.domain.chunking import make_chunker
from clinic_rag.domain.models import ChunkDraft, ParsedDocument

CONFIG_IDS = ["fixed_400_80", "recursive_400_80", "markdown_600", "markdown_300"]

# Markdown-ish alphabet: headings, separators, Spanish accents, emoji and CR-free
# newlines (the caller canonicalises CRLF before chunking).
ALPHABET = (
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "áéíóúñüÁÉÍÓÚÑÜ"
    "0123456789"
    "  \n\n\n#.#-*`:;,!?¿¡()[]{}"
    "ñ🦷"
)


def _doc(text: str) -> ParsedDocument:
    return ParsedDocument(title="Prueba", text=text)


def _assert_invariants(canonical: str, chunks: list[ChunkDraft], size: int) -> None:
    starts = [chunk.start for chunk in chunks]
    assert starts == sorted(starts)
    covered = [False] * len(canonical)
    for chunk in chunks:
        assert canonical[chunk.start : chunk.end] == chunk.text
        assert chunk.text
        assert chunk.text == chunk.text.strip()
        for index in range(chunk.start, chunk.end):
            covered[index] = True
        if len(chunk.text) > size:
            # Only an unbreakable token may exceed the configured size.
            assert " " not in chunk.text
            assert "\n" not in chunk.text
            assert "\t" not in chunk.text
    for index, char in enumerate(canonical):
        if not char.isspace():
            assert covered[index], f"character {index} is not covered by any chunk"


@settings(max_examples=300, deadline=None)
@given(st.text(alphabet=ALPHABET, max_size=1200))
def test_chunking_invariants_for_every_strategy(text: str) -> None:
    for config_id in CONFIG_IDS:
        chunker = make_chunker(config_id)
        chunks = chunker.chunk(_doc(text))
        _assert_invariants(text, chunks, chunker.config.size)
        assert chunks == chunker.chunk(_doc(text))


@settings(max_examples=300, deadline=None)
@given(st.text(alphabet=ALPHABET, max_size=1200))
def test_fixed_and_recursive_overlap_never_exceeds_the_config(text: str) -> None:
    for config_id in ["fixed_400_80", "recursive_400_80"]:
        chunker = make_chunker(config_id)
        chunks = chunker.chunk(_doc(text))
        for previous, current in pairwise(chunks):
            assert previous.end - current.start <= chunker.config.overlap


@settings(max_examples=300, deadline=None)
@given(st.text(alphabet=ALPHABET, max_size=1200))
def test_markdown_chunks_never_exceed_the_configured_size(text: str) -> None:
    for config_id in ["markdown_600", "markdown_300"]:
        chunker = make_chunker(config_id)
        for chunk in chunker.chunk(_doc(text)):
            assert len(chunk.text) <= chunker.config.size or " " not in chunk.text
