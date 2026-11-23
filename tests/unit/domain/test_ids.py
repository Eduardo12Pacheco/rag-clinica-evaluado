"""Tests for deterministic identifiers and slugs."""

from __future__ import annotations

from clinic_rag.domain.ids import chunk_id, profile_slug, slugify


def test_chunk_id_format_and_stability() -> None:
    first = chunk_id("servicios-y-precios", 2, 7, "Limpieza dental")
    assert first == chunk_id("servicios-y-precios", 2, 7, "Limpieza dental")
    assert first.startswith("servicios-y-precios:v2:0007:")
    assert len(first.rsplit(":", 1)[1]) == 8


def test_chunk_id_changes_with_content() -> None:
    assert chunk_id("doc", 1, 1, "a") != chunk_id("doc", 1, 1, "b")


def test_chunk_id_ordinal_is_zero_padded() -> None:
    assert chunk_id("doc", 1, 42, "x").split(":")[2] == "0042"


def test_slugify() -> None:
    assert slugify("Servicios y precios") == "servicios-y-precios"
    assert slugify("  ¿Dónde está Urdesa?  ") == "donde-esta-urdesa"
    assert slugify("Samborondón") == "samborondon"
    assert slugify("---") == ""


def test_profile_slug() -> None:
    assert profile_slug("fake-hash-256") == "fake_hash_256"
    assert profile_slug("ollama-bge-m3-1024") == "ollama_bge_m3_1024"
    assert profile_slug("A.B c") == "a_b_c"
