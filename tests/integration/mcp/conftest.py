"""Shared fixtures for the MCP server integration suite (T14)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

import clinic_rag
from clinic_rag import ClinicRag, Settings

SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"
KB = SAMPLE / "kb"
INTERNAL = SAMPLE / "kb-internal"


@pytest.fixture(scope="session")
def mcp_rag(tmp_path_factory: pytest.TempPathFactory) -> Iterator[ClinicRag]:
    """A seeded fake-profile facade shared by the read-only MCP tests."""
    home = tmp_path_factory.mktemp("mcp-home")
    rag = ClinicRag.from_settings(Settings(home=home, fake=True))
    rag.ingest_path(KB)
    rag.ingest_path(INTERNAL)
    try:
        yield rag
    finally:
        rag.close()


@pytest.fixture
def anyio_backend() -> str:
    """Run every async MCP test with asyncio (D3)."""
    return "asyncio"


@pytest.fixture(scope="session")
def seeded_home(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A fake-profile home seeded with the 16 bundled documents."""
    home = tmp_path_factory.mktemp("mcp-stdio-home")
    rag = ClinicRag.from_settings(Settings(home=home, fake=True))
    try:
        rag.ingest_path(KB)
        rag.ingest_path(INTERNAL)
    finally:
        rag.close()
    return home
