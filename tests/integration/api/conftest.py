"""Shared fixtures for the REST API integration suite (T15)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from clinic_rag.adapters.api.app import create_app
from clinic_rag.adapters.storage.auth_repo import ensure_demo_users
from clinic_rag.bootstrap import build_container
from clinic_rag.config import Settings
from support.api_client import PASSWORDS, SAMPLE


@pytest.fixture
def seeded_home(tmp_path: Path) -> Path:
    """Seed the 16 bundled documents and the three demo operators."""
    container = build_container(Settings(home=tmp_path, fake=True))
    try:
        container.ingest.ingest_path(SAMPLE / "kb")
        container.ingest.ingest_path(SAMPLE / "kb-internal")
        ensure_demo_users(container.auth, PASSWORDS)
    finally:
        container.close()
    return tmp_path


@pytest.fixture
def api_app(seeded_home: Path):
    """Application bound to the seeded temporary home."""
    app = create_app(Settings(home=seeded_home, fake=True, ui_dir=seeded_home / "no-ui"))
    try:
        yield app
    finally:
        pass


@pytest.fixture
def client(api_app) -> Iterator[object]:
    """TestClient with lifespan (MCP session managers included)."""
    with TestClient(api_app) as test_client:
        yield test_client
